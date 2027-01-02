"""Future worker. Never called by the preparation checks."""

import asyncio
import json
import resource
import sys
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter_ns

type Data = dict[str, object]


def threads(name: str, d: str, workers: int, shared: bool, asynchronous: bool) -> Data:
    from .adapters import adapter, native, parity
    from .cases import manual

    if workers not in (1, 2, 4) or name not in native:
        raise NotImplementedError("native plans only")
    run = adapter(name, d)
    batch = parity(run, d)
    expected = list(map(manual(d), batch))
    plans = [run if shared else adapter(name, d) for _ in range(workers)]

    def chunk(i: int) -> list[tuple[int, object, int]]:
        values = []
        for j in range(i, len(batch), workers):
            start = perf_counter_ns()
            value = plans[i](batch[j])
            values.append((j, value, perf_counter_ns() - start))
        return values

    async def dispatch(pool: ThreadPoolExecutor) -> list[list[tuple[int, object, int]]]:
        loop = asyncio.get_running_loop()
        jobs = [loop.run_in_executor(pool, chunk, i) for i in range(workers)]
        # Bound selector sleeps even if cross-thread wakeups are delayed.
        for _ in range(20):
            _, pending = await asyncio.wait(jobs, timeout=0.05)
            if not pending:
                return [job.result() for job in jobs]
        raise TimeoutError("async dispatch did not complete")

    if workers == 1:
        groups = [chunk(0)]
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            groups = (
                asyncio.run(dispatch(pool))
                if asynchronous
                else list(pool.map(chunk, range(workers)))
            )
    ordered = sorted(item for group in groups for item in group)
    if [v for _, v, _ in ordered] != expected:
        raise AssertionError("parallel replay")
    return {
        "workers": workers,
        "shared": shared,
        "async": asynchronous,
        "service_ns": [ns for _, _, ns in ordered],
    }


def sample(name: str, d: str, wire: bool) -> Data:
    from research.policy.oracle import problems

    from .adapters import adapter, parity
    from .cases import domains, normalize

    p = problems[domains.index(d)]
    facts = p.points()
    start = perf_counter_ns()
    run = adapter(name, d)
    setup = perf_counter_ns() - start
    batch = parity(run, d)

    def single(i: int) -> object:
        return run(normalize(d, facts[i]) if wire else batch[i])

    gold = [p.answer(f) for f in facts]

    def sweep() -> list[object]:
        return [single(i) for i in range(32)]

    if sweep() != gold:
        raise AssertionError("warmup")
    timings = []
    for _ in range(3):
        start = perf_counter_ns()
        got = sweep()
        elapsed = perf_counter_ns() - start
        if got != gold:
            raise AssertionError("drift")
        timings.append(elapsed)
    return {"setup_ns": setup, "batch_ns": timings, "decisions": 32, "wire": wire}


def phases(d: str) -> Data:
    start = perf_counter_ns()
    from decisionroom import Matrix

    imported = perf_counter_ns() - start
    from research.policy.oracle import problems

    from .cases import document, domains, normalize

    p = problems[domains.index(d)]
    f = p.points()[0]
    x = normalize(d, f)
    text = json.dumps(document(d))
    start = perf_counter_ns()
    spec = json.loads(text)
    parsed = perf_counter_ns()
    plan = Matrix(spec)
    built = perf_counter_ns()
    plan.publish()
    validated = perf_counter_ns()
    compiled = plan.compiled()
    ready = perf_counter_ns()
    first = compiled.evaluate(x)
    done = perf_counter_ns()
    if first != p.answer(f) or plan.evaluate(x) != first:
        raise AssertionError("first")
    tracemalloc.start()
    before = tracemalloc.take_snapshot()
    retained = Matrix(spec).compiled()
    after = tracemalloc.take_snapshot()
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    if retained.evaluate(x) != first:
        raise AssertionError("memory probe")
    return {
        "import_ns": imported,
        "parse_ns": parsed - start,
        "construct_ns": built - parsed,
        "publish_ns": validated - built,
        "compile_ns": ready - validated,
        "first_ns": done - ready,
        "peak_python_bytes": peak,
        "net_blocks": sum(s.count_diff for s in after.compare_to(before, "filename")),
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }


def execute(task: str, name: str, d: str) -> Data:
    if task == "phases":
        return phases(d)
    if task == "cold":
        from decisionroom import Matrix

        from .cases import document, manual

        row = {"flagged": 0, "quantity": 1, "cents": 75000, "days": 0, "kind": 1}
        if Matrix(document(d)).evaluate(row) != manual(d)(row):
            raise AssertionError("cold")
        return {"cold": "standard"}
    if task in ("normalized", "wire"):
        return sample(name, d, task == "wire")
    if task.startswith("scale"):
        from .cases import scale_check

        n = int(task[5:])
        return {
            "exclusive": scale_check(n, False, name, True),
            "overlap": scale_check(n, True, name, True),
            "gap": scale_check(n, False, name) if name != "compiled" else "unsupported",
        }
    if task in ("serial", "two", "four", "async", "isolated"):
        return threads(
            name, d, {"serial": 1, "four": 4}.get(task, 2), task != "isolated", task == "async"
        )
    raise ValueError("task")


def main() -> None:
    from .campaign import gil, guard

    guard()
    if sys.argv[1] != "--execute-approved":
        raise SystemExit("approval required")
    try:
        data = execute(*sys.argv[2:5])
        output = {
            "status": "checked" if sys.argv[2].startswith("scale") else "measured",
            "data": data,
            "gil": gil(),
        }
    except TimeoutError as exc:
        output = {"status": "timed out", "detail": str(exc)}
    except (ModuleNotFoundError, ImportError, MemoryError) as exc:
        output = {"status": "blocked", "detail": str(exc)}
    except NotImplementedError as exc:
        output = {"status": "unsupported", "detail": str(exc)}
    except AssertionError as exc:
        output = {"status": "incorrect", "detail": repr(exc)[:500]}
    except Exception as exc:
        output = {"status": "blocked", "detail": repr(exc)[:500]}
    print(json.dumps(output, sort_keys=True))


if __name__ == "__main__":
    main()
