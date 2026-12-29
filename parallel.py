"""Measure ordered batches from existing typed records including worker startup."""

import json
import statistics
import sys
from pathlib import Path
from time import perf_counter

from decisionroom import Matrix
from decisionroom.examples import cases, example


def run(domain):
    m = Matrix(example(domain)).publish()
    plan = m.compiled()
    base = list(cases(domain))
    rows = [base[i % len(base)] for i in range(1000000)]
    expected = list(m.batch(base))
    expected = [expected[i % len(base)] for i in range(len(rows))]
    samples = {"serial": [], "two_workers": []}
    for i in range(4):
        for workers in (2, 1) if i % 2 else (1, 2):
            t = perf_counter()
            result = list(plan.batch(rows, workers=workers))
            elapsed = perf_counter() - t
            assert result == expected
            if i:
                samples["serial" if workers == 1 else "two_workers"].append(elapsed)
    print(domain, samples, flush=True)
    return {k: {"median_s": statistics.median(v), "samples": v} for k, v in samples.items()}


if __name__ == "__main__":
    assert __debug__
    gil = getattr(sys, "_is_gil_enabled", lambda: True)()
    out = {
        "runtime": sys.version,
        "gil": gil,
        "mode": "processes" if gil else "threads",
        "domains": {d: run(d) for d in ["maintenance", "procurement"]},
    }
    Path(f"parallel-{sys.version_info.minor}{'' if gil else 't'}.json").write_text(
        json.dumps(out, indent=2)
    )
