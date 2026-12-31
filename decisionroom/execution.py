"""Specialize validation and mask intersection for small, frequently used schemas."""

import collections.abc as abc
import sys
from bisect import bisect_right
from functools import lru_cache
from itertools import batched
from typing import Protocol, runtime_checkable

from .matrix import Matrix, Record, Result, require


@runtime_checkable
class Evaluator(Protocol):
    def __call__(self, row: object) -> Result: ...


evaluate_worker: Evaluator
type Rows = abc.Iterable[object]
type Outputs = abc.Iterator[Result]


def compile_plan(table: Matrix) -> Evaluator:
    # Only integer positions enter the template. All field names, values and policy
    # definitions stay in the closure environment, including arbitrary user strings.
    env: dict[str, object] = {
        "bisect": bisect_right,
        "slow": table.evaluate,
        "resolve": table._value,
    }
    lines = [
        "def evaluate(row):",
        f"    if type(row) is not dict or len(row)!={len(table._index)}:return slow(row)",
        f"    bits={table._full}",
        "    try:",
    ]
    for i, (name, field, edges, masks) in enumerate(table._index):
        # Coalesce adjacent intervals whose masks agree.
        reduced = [
            (edge, mask)
            for j, (edge, mask) in enumerate(zip(edges, masks, strict=True))
            if j == 0 or masks[j - 1] != mask
        ]
        edges, packed = zip(*reduced, strict=True)
        env[f"k{i}"] = name
        env[f"edges{i}"] = edges
        env[f"masks{i}"] = packed
        env[f"encode{i}"] = (
            lru_cache(maxsize=2048, typed=True)(field.encode)
            if field.kind == "date"
            else field.encode
        )
        lines.append(f"        v=row[k{i}]")
        if field.kind == "category":
            env[f"lookup{i}"] = {
                choice: packed[bisect_right(edges, j) - 1]
                for j, choice in enumerate(field.choices)
            }
            lines.append(f"        bits &= lookup{i}[v]")
            continue
        if field.kind == "date" and field.high - field.low < 8000:
            env[f"lookup{i}"] = {
                field.wire(v): packed[bisect_right(edges, v) - 1]
                for v in range(field.low, field.high + 1)
            }
            lines.append(f"        bits &= lookup{i}[v]")
            continue
        if field.kind == "integer":
            env[f"lo{i}"] = field.low
            env[f"hi{i}"] = field.high
            lines.append(
                f"        if type(v) is not int or not lo{i}<=v<=hi{i}:return slow(row)"
            )
        elif field.kind == "boolean":
            lines.append("        if type(v) is not bool:return slow(row)")
        elif field.kind == "decimal" and field.scale == 2:
            env[f"lo{i}"] = field.low
            env[f"hi{i}"] = field.high
            lines.extend(
                [
                    "        if type(v) is str and 4<=len(v)<=21 and v[-3]=='.' and v.isascii() and (digits:=v.replace('.','',1)).isdigit():",
                    "            v=int(digits)",
                    f"            if not lo{i}<=v<=hi{i}:return slow(row)",
                    "        else:",
                    f"            v=encode{i}(v)",
                ]
            )
        else:
            lines.append(f"        v=encode{i}(v)")
        if len(edges) == 2:
            lines.append(f"        bits &= masks{i}[v>=edges{i}[1]]")
        elif len(edges) > 2:
            lines.append(f"        bits &= masks{i}[bisect(edges{i},v)-1]")
        else:
            lines.append(f"        bits &= masks{i}[0]")
    lines.extend(
        [
            "    except (KeyError, ValueError, TypeError):return slow(row)",
            "    return resolve(bits)",
        ]
    )
    if table._mode == "first" and len(table._rows) <= 10:
        env["answers"] = [None] + [
            table._rows[(v & -v).bit_length() - 1][2] for v in range(1, table._full + 1)
        ]
        lines[-1] = "    return answers[bits]"
    exec(compile("\n".join(lines), "<decisionroom-plan>", "exec"), env)
    evaluator: object = env["evaluate"]
    if not isinstance(evaluator, Evaluator):
        raise TypeError("Expected compiled evaluator")
    return evaluator


def setup_worker(doc: Record) -> None:
    global evaluate_worker
    evaluate_worker = Matrix(doc).compiled().evaluate


def worker(rows: Rows) -> list[Result]:
    return list(map(evaluate_worker, rows))


class Compiled:
    def __init__(self, table):  # type: (Matrix) -> None
        self._table = Matrix(table.document).publish()
        self.evaluate = compile_plan(self._table)

    def batch(self, records, *, workers=1, chunk_size=4096, backend="auto"):  # type: (Rows,int,int,str) -> Outputs
        """Ordered, bounded submission. Process inputs must be pickleable."""
        require(
            workers >= 1 and chunk_size > 0 and backend in ("auto", "threads", "processes"),
            "Invalid worker options",
        )
        if workers == 1:
            yield from map(self.evaluate, records)
            return
        from collections import deque
        from concurrent.futures import Executor, Future, ProcessPoolExecutor, ThreadPoolExecutor

        executor: Executor
        from multiprocessing import get_context

        if backend == "auto":
            backend = (
                "processes" if getattr(sys, "_is_gil_enabled", lambda: True)() else "threads"
            )
        if backend == "processes":
            executor = ProcessPoolExecutor(
                mp_context=get_context("spawn"),
                max_workers=workers,
                initializer=setup_worker,
                initargs=(self._table.document,),
            )
            fn = worker
        else:
            executor = ThreadPoolExecutor(max_workers=workers)

            def run(rows: Rows) -> list[Result]:
                return list(map(self.evaluate, rows))

            fn = run
        with executor as pool:
            pending: deque[Future[list[Result]]] = deque()
            for block in batched(records, chunk_size):
                pending.append(pool.submit(fn, block))
                if len(pending) >= 2 * workers:
                    yield from pending.popleft().result()
            for future in pending:
                yield from future.result()
