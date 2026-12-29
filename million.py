"""One million synthetic records per domain. All output changes checked independently."""

import json
import resource
import statistics
import time
from datetime import date, timedelta
from pathlib import Path

from decisionroom import Matrix
from decisionroom.examples import example


def run(domain, n):
    buy = domain == "procurement"
    spec = example(domain)
    m = Matrix(spec).publish()
    limit = 200000 if buy else 75000
    delta = 1000
    spec["version"] += 1
    spec["rules"][2]["when"][0][2] = "2010.00" if buy else "760.00"
    new = Matrix(spec).publish()
    dates = [(date(2025, 1, 1) + timedelta(days=i)).isoformat() for i in range(1095)]
    amounts = [f"{i // 100}.{i % 100:02}" for i in range(limit * 2)]
    keys = list(spec["fields"])
    labels = ["director", "finance", "manager"] if buy else ["safety", "quality", "manager"]
    cats = spec["fields"][keys[-1]]["choices"]

    def rows():
        for i in range(n):
            yield dict(
                zip(
                    keys,
                    [
                        i % 13 == 0,
                        i % 7,
                        amounts[i * 7919 % len(amounts)],
                        dates[i % 1095],
                        cats[i % 3],
                    ],
                    strict=True,
                )
            )

    def direct(i, threshold):
        if i % 13 == 0 or (i % 3 == 0 and (i % 7 < 2 if buy else i % 7 >= 2)):
            return labels[0]
        return (
            labels[1] if i * 7919 % len(amounts) >= threshold or i % 1095 < 365 else labels[2]
        )

    expected = [direct(i, limit) for i in range(n)]
    diff = [
        {"index": i, "before": old, "after": other}
        for i, old in enumerate(expected)
        if old != (other := direct(i, limit + delta))
    ]
    start = time.perf_counter()
    out = list(m.batch(rows()))
    t1 = time.perf_counter()
    assert out == expected
    compiled = m.compiled()
    tc = time.perf_counter()
    answer = list(compiled.batch(rows()))
    packed = time.perf_counter() - tc
    assert answer == expected
    del answer
    t2 = time.perf_counter()
    snap = m.prepare(rows()).index(keys[2])
    t3 = time.perf_counter()
    samples = {"incremental": [], "scan": []}
    for trial in range(6):
        for use_index in (True, False) if trial % 2 else (False, True):
            begin = time.perf_counter()
            report = snap.preview(new, incremental=use_index)
            seconds = time.perf_counter() - begin
            assert report["changes"] == diff
            if use_index:
                fast = report
            if trial:
                samples["incremental" if use_index else "scan"].append(seconds)
    t4 = time.perf_counter()
    actual = m.impact(new, rows())
    t5 = time.perf_counter()
    assert diff == fast["changes"] == actual and len(snap) == n
    return {
        "domain": domain,
        "n": n,
        "batch_s": t1 - start,
        "compiled_with_generation_s": packed,
        "prepare_index_s": t3 - t2,
        "incremental_s": statistics.median(samples["incremental"]),
        "prepared_scan_s": statistics.median(samples["scan"]),
        "samples_s": samples,
        "rescan_s": t5 - t4,
        "examined": fast["examined"],
        "changes": len(diff),
        "process_peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }


if __name__ == "__main__":
    assert __debug__
    results = []
    for name in ["maintenance", "procurement"]:
        results.append(run(name, 1000000))
        print(results[-1], flush=True)
    Path("million.json").write_text(json.dumps(results, indent=2))
