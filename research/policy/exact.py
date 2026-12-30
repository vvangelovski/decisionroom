"""Finite integer semantics and deletion-only optimization. No engine dependency."""

from dataclasses import dataclass, replace
from itertools import combinations, product
from math import prod
from operator import eq, ge, gt, le, lt, ne

type Point = tuple[int, ...]
type Term = tuple[int, str, int]
type Indices = tuple[int, ...]
type Plan = tuple[tuple[int, Indices], ...]
type Value = int | str
type Key = tuple[str, Value | None]
OPS = {"==": eq, "!=": ne, "<": lt, "<=": le, ">": gt, ">=": ge}


@dataclass(frozen=True)
class Row:
    name: str
    tests: tuple[Term, ...]
    result: Value


@dataclass(frozen=True)
class Table:
    domain: str
    axes: tuple[tuple[str, int], ...]
    mode: str
    rows: tuple[Row, ...]


@dataclass(frozen=True)
class Search:
    status: str
    candidates: int | None = None
    winners: tuple[Plan, ...] = ()


def points(t: Table) -> tuple[Point, ...]:
    return tuple(product(*(range(n) for _, n in t.axes)))


def observe(t: Table, p: Point) -> tuple[Key, tuple[str, ...], tuple[str, ...]]:
    hits = [r for r in t.rows if all(OPS[op](p[i], v) for i, op, v in r.tests)]
    names = tuple(r.name for r in hits)
    if not hits:
        return ("gap", None), names, ()
    if t.mode == "unique" and len(hits) > 1:
        return ("overlap", None), names, ()
    value = hits[0].result
    return (type(value).__name__, value), names, names[:1]


def keys(t: Table) -> tuple[Key, ...]:
    return tuple(observe(t, p)[0] for p in points(t))


def apply(t: Table, plan: Plan) -> Table:
    return replace(
        t,
        rows=tuple(
            replace(t.rows[i], tests=tuple(t.rows[i].tests[j] for j in js)) for i, js in plan
        ),
    )


def cost(plan: Plan) -> tuple[int, int]:
    return len(plan), sum(len(js) for _, js in plan)


def minimize(t: Table, budget: int = 4096) -> Search:
    if t.mode not in ("first", "unique") or not t.rows or not t.axes:
        return Search("unsupported")
    if len(t.axes) > 6 or len(t.rows) > 6 or any(len(r.tests) > 6 for r in t.rows):
        return Search("inconclusive")
    if (
        not t.domain.strip()
        or len({r.name for r in t.rows}) != len(t.rows)
        or len({k for k, _ in t.axes}) != len(t.axes)
        or any(type(n) is not int or n < 1 or not k.isidentifier() for k, n in t.axes)
        or any(type(r.result) not in (int, str) or not r.name.strip() for r in t.rows)
        or any(
            op not in OPS
            or type(i) is not int
            or not 0 <= i < len(t.axes)
            or type(v) is not int
            or not 0 <= v < t.axes[i][1]
            for r in t.rows
            for i, op, v in r.tests
        )
    ):
        return Search("unsupported")
    if prod(n for _, n in t.axes) > 32:
        return Search("inconclusive")
    count = prod(1 + (1 << len(r.tests)) for r in t.rows) - 1
    if type(budget) is not int or count > min(budget, 4096):
        return Search("inconclusive", count)
    choices: list[list[Indices | None]] = []
    for row in t.rows:
        n = len(row.tests)
        choices.append([None, *[js for k in range(n + 1) for js in combinations(range(n), k)]])
    gold = keys(t)
    best = (7, 37)
    winners: list[Plan] = []
    for selection in product(*choices):
        plan = tuple((i, js) for i, js in enumerate(selection) if js is not None)
        if not plan or cost(plan) > best or keys(apply(t, plan)) != gold:
            continue
        if cost(plan) < best:
            winners = []
            best = cost(plan)
        winners.append(plan)
    return Search("optimal", count, tuple(sorted(winners)))
