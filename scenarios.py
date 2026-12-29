"""Cross-check incremental changes, calculations and recovery against independent rules."""

import json
import os
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from random import Random
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from decisionroom import Matrix
from decisionroom.examples import cases, example
from decisionroom.expressions import Expressions, ref
from decisionroom.registry import Registry


def run(domain):
    buy = domain == "procurement"
    m = Matrix(example(domain))
    rng = Random(4401)
    names = list(example(domain)["fields"])
    records = list(cases(domain))
    cats = example(domain)["fields"][names[-1]]["choices"]
    for _ in range(5000):
        records.append(
            dict(
                zip(
                    names,
                    [
                        rng.choice([True, False]),
                        rng.randrange(101),
                        str(Decimal(rng.randrange(400001)) / 100),
                        (date(2023, 1, 1) + timedelta(days=rng.randrange(2000))).isoformat(),
                        rng.choice(cats),
                    ],
                    strict=True,
                )
            )
        )
    limit = Decimal(2000 if buy else 750)

    def oracle(row):
        flag, n, cost, day, kind = (row[k] for k in names)
        if flag or (kind == cats[0] and (n < 2 if buy else n >= 2)):
            return "director" if buy else "safety"
        if Decimal(cost) >= limit or day < "2026-01-01":
            return "finance" if buy else "quality"
        return "manager"

    expected = list(map(oracle, records))
    analysis = m.analyze()
    plan = m.compiled()
    assert list(plan.batch(records)) == expected
    assert list(map(analysis.diagram.evaluate, records)) == expected
    session = m.session(records[0])
    assert list(map(session.patch, records)) == expected
    facts = records[0]
    seq = [{names[2]: r[names[2]]} for r in records]
    truth = [oracle(facts | r) for r in seq]
    timings = {}
    for name, fn in [
        ("patch", session.patch),
        ("compiled", lambda r: plan.evaluate(facts | r)),
        ("standard", lambda r: m.evaluate(facts | r)),
    ]:
        samples = []
        session.patch(facts)
        for _ in range(9):
            start = perf_counter_ns()
            values = list(map(fn, seq))
            samples.append((perf_counter_ns() - start) / len(seq) / 1000)
            assert values == truth
        timings[name] = {"median_us": median(samples[1:]), "samples_us": samples[1:]}
    expr = (
        Expressions()
        .when("threshold", ref("price") * ref("qty") >= ref("limit"), then="review")
        .when("routine", then="pass")
    )
    for r in records:
        amount = Decimal(r[names[2]])
        qty = r[names[1]]
        assert expr.evaluate({"price": amount, "qty": qty, "limit": limit}) == (
            "review" if int(amount * 100) * qty >= int(limit * 100) else "pass"
        )
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "policy.sqlite"
        now = datetime(2026, 1, 1, tzinfo=UTC)

        def open_store():
            return Registry(path, reviewers=["r"], operators=["o"], clock=lambda: now)

        s = open_store()
        d = m.document
        d["version"] = 4
        d["rules"][2]["when"][0][2] = str(limit + Decimal("0.01"))
        day = now.date()
        for version, t in [(3, m), (4, Matrix(d))]:
            release = s.propose(t)
            release.submit("a", "change")
            s.approve(domain, version, "r", "verified")
            release.activate("o", "rollout")
            s.schedule(domain, version, "o", "date", start=day, replace=version == 4)
            now += timedelta(days=1)
        s.close()
        crash = subprocess.run(
            [
                sys.executable,
                "-S",
                "-c",
                """import os,sqlite3,sys
db=sqlite3.connect(sys.argv[1])
db.execute('BEGIN IMMEDIATE')
db.execute("INSERT INTO events(domain,version,actor,action,reason) VALUES(?,3,'o','rollback','crash')",(sys.argv[2],))
os._exit(61)""",
                os.fspath(path),
                domain,
            ],
            check=False,
        )
        assert crash.returncode == 61
        s = open_store()
        assert s.current(domain) == 4 and len(s.history(domain)) == 8
        old = s.simulate(
            domain, [(day, x) for x in records[:162]], known_at=now - timedelta(days=2)
        )
        assert [o.value for o in old] == expected[:162]
        s.activate(domain, 3, "o", "rollback", expected=4, rollback=True)
        s.retire(domain, 4, "o", "withdraw")
        assert s.current(domain) == s.resolve(domain, effective_on=day).document["version"] == 3
        s.close()
    return {
        "rows": len(records),
        "recovery": "passed",
        "one_field": timings,
        "diagram": analysis.complexity,
        "regions": len(analysis.diagram.regions()),
    }


if __name__ == "__main__":
    assert __debug__
    Path("scenarios.json").write_text(
        json.dumps({d: run(d) for d in ["maintenance", "procurement"]}, indent=2)
    )
