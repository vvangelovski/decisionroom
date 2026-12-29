"""Coverage capacity probe with independent Boolean inputs."""

import json
import statistics
from pathlib import Path
from time import perf_counter_ns

from decisionroom import Matrix
from decisionroom.dsl import Rules, boolean


def probe(n):
    fields = [boolean(f"flag{i:02}") for i in range(n)]
    builder = Rules("audit", 1, *fields)
    for f in fields:
        builder.when(f.name, f.is_(True), then="review")
    m = builder.when("ordinary", then="ok").build()
    times = []
    for i in range(8):
        start = perf_counter_ns()
        report = m.check()
        ms = (perf_counter_ns() - start) / 1e6
        if i:
            times.append(ms)
        assert report["cells"] == 2**n and not report["issues"] and not report["unreachable"]
    return {"n": n, "median_ms": statistics.median(times), "samples_ms": times, **report}, m


if __name__ == "__main__":
    assert __debug__
    results = []
    for n in [8, 20, 40, 64]:
        report, m = probe(n)
        print(n, report["states"], report["median_ms"])
        results.append(report)
    doc = m.document
    doc["mode"] = "collect"
    try:
        Matrix(doc).check()
    except ValueError as e:
        assert "budget" in str(e)
    else:
        raise AssertionError("Expected state budget to stop exponential example")
    Path("symbolic.json").write_text(json.dumps(results, indent=2))
