import json
import statistics
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from random import Random
from time import perf_counter_ns

import django
import rule_engine
from django.conf import settings

from decisionroom import Matrix
from decisionroom.examples import cases, example

settings.configure(
    SECRET_KEY="lab",
    USE_TZ=True,
    INSTALLED_APPS=[
        "django.contrib.auth",
        "django.contrib.contenttypes",
        "viewflow",
        "viewflow.workflow",
        "comparison",
    ],
    DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
)
django.setup()
from django.core.management import call_command
from django.db import connection, transaction
from viewflow.workflow.models import Task

from comparison.flows import Record, Routing, escalation, severe

call_command("migrate", verbosity=0)
with connection.schema_editor() as schema:
    schema.create_model(Record)


def time_suite(methods, rows, expected, runs):
    raw = {k: [] for k in methods}
    keys = list(methods)
    for i in range(runs + 1):
        j = i % len(keys)
        for k in keys[j:] + keys[:j]:
            fn = methods[k]
            t = perf_counter_ns()
            answer = [fn(row) for row in rows]
            elapsed = (perf_counter_ns() - t) / 1000 / len(rows)
            assert answer == expected, (
                k,
                next(
                    (x, y, z) for x, y, z in zip(rows, expected, answer, strict=True) if y != z
                ),
            )
            if i:
                raw[k].append(round(elapsed, 4))
    print({k: round(statistics.median(v), 3) for k, v in raw.items()}, flush=True)
    return {k: {"median_us": statistics.median(v), "samples_us": v} for k, v in raw.items()}


def run(domain):
    doc = example(domain)
    m = Matrix(doc).publish()
    items = list(cases(domain))
    buy = domain == "procurement"
    labels = ["director", "finance", "manager"] if buy else ["safety", "quality", "manager"]

    def direct(f):
        return labels[0] if severe(f) else labels[1] if escalation(f) else labels[2]

    exprs = (
        [
            "high",
            'supplier == "new" and bids < 2',
            "amount.to_flt >= 2000",
            'due < "2026-01-01"',
        ]
        if buy
        else [
            "urgent",
            'asset == "press" and repairs >= 2',
            "cost.to_flt >= 750",
            'inspection < "2026-01-01"',
        ]
    )
    rules = [rule_engine.Rule(s) for s in exprs]

    high = f"({exprs[0]} or ({exprs[1]}))"
    normal = f"(({exprs[2]}) or ({exprs[3]}))"
    single = rule_engine.Rule(
        f'{high} ? "{labels[0]}" : ({normal} ? "{labels[1]}" : "{labels[2]}")'
    )
    joint_score = rule_engine.Rule(
        " + ".join(f"(({expr}) ? {w} : 0)" for expr, w in zip(exprs, [8, 4, 2, 1], strict=True))
    )

    def pair(i, j):
        return '["' + labels[i] + '","' + labels[j] + '"]'

    raised = exprs[2].replace(">=", ">")
    joint_change = rule_engine.Rule(
        f"{high} ? {pair(0, 0)} : (({exprs[3]}) or ({raised}) ? {pair(1, 1)} : (({exprs[2]}) ? {pair(1, 2)} : {pair(2, 2)}))"
    )

    def other(f):
        for i, r in enumerate(rules):
            if r.matches(f):
                return labels[i // 2]
        return labels[2]

    def native(f):
        p = Routing.start.run(_process_data=f.copy())
        node = Task.objects.get(
            process=p, flow_task__in=[Routing.severe, Routing.escalated, Routing.standard]
        ).flow_task.name
        return labels[["severe", "escalated", "standard"].index(node)]

    def stored(fn):
        @transaction.atomic
        def store(f):
            obj = Record.objects.create(facts=f, route=fn(f))
            return Record.objects.get(pk=obj.pk).route

        return store

    edges = items.copy()
    rng = Random(1301)
    for _ in range(10000 - len(edges)):
        cents = rng.randrange(400000 if buy else 150000)
        row = [
            rng.random() < 0.15,
            rng.randrange(0, 9),
            f"{cents // 100}.{cents % 100:02}",
            (date(2026, 1, 1) + timedelta(days=rng.randrange(-365, 730))).isoformat(),
            rng.choice(["new", "local", "approved"] if buy else ["press", "pump", "motor"]),
        ]
        items.append(dict(zip(edges[0], row, strict=True)))
    expected = list(map(direct, items))
    assert set(expected) == set(labels)
    for item in edges:
        receipt = m.decide(item).evidence
        assert m.replay(json.loads(json.dumps(receipt))).value == direct(item)
    print(domain, len(items), flush=True)
    pure = time_suite(
        {
            "Python": direct,
            "Decisionroom": m.evaluate,
            "Compiled": m.compiled().evaluate,
            "rule-engine": other,
            "single expression": single.evaluate,
        },
        items,
        expected,
        10,
    )
    weights = [8, 4, 2, 1, 0]
    scores = m.document
    scores["mode"] = "sum"
    for row, weight in zip(scores["rules"], weights, strict=True):
        row["then"] = weight
    scoring = Matrix(scores).publish()

    def score_py(f):

        if buy:
            return (
                8 * f["high"]
                + 4 * (f["supplier"] == "new" and f["bids"] < 2)
                + 2 * (Decimal(f["amount"]) >= 2000)
                + (f["due"] < "2026-01-01")
            )
        return (
            8 * f["urgent"]
            + 4 * (f["asset"] == "press" and f["repairs"] >= 2)
            + 2 * (Decimal(f["cost"]) >= 750)
            + (f["inspection"] < "2026-01-01")
        )

    def score_expr(f):
        return sum(w for w, r in weighted if r.matches(f))

    weighted = list(zip(weights[:4], rules, strict=True))
    scores_out = time_suite(
        {
            "Python": score_py,
            "Decisionroom": scoring.evaluate,
            "Compiled": scoring.compiled().evaluate,
            "rule-engine": score_expr,
            "single expression": joint_score.evaluate,
        },
        items,
        list(map(score_py, items)),
        10,
    )
    candidate = m.document
    candidate["version"] += 1
    candidate["rules"][2]["when"][0][-1] = "2000.01" if buy else "750.01"
    new = Matrix(candidate).publish()
    threshold = rule_engine.Rule(exprs[2].replace(">=", ">"))

    def change_expr(f):
        if rules[0].matches(f) or rules[1].matches(f):
            return labels[0], labels[0]
        overdue = rules[3].matches(f)
        return (
            labels[1] if overdue or rules[2].matches(f) else labels[2],
            labels[1] if overdue or threshold.matches(f) else labels[2],
        )

    def change_py(f):

        if severe(f):
            return labels[0], labels[0]
        if f["due" if buy else "inspection"] < "2026-01-01":
            return labels[1], labels[1]
        n = Decimal(f["amount" if buy else "cost"])
        limit = 2000 if buy else 750
        return labels[1] if n >= limit else labels[2], labels[1] if n > limit else labels[2]

    pairs = list(map(change_py, items))
    changes = m.impact(new, items)
    assert changes == [
        {"index": i, "before": x, "after": y} for i, (x, y) in enumerate(pairs) if x != y
    ]
    impact = time_suite(
        {
            "Python": change_py,
            "Decisionroom": m.comparator(new),
            "rule-engine": change_expr,
            "single expression": joint_change.evaluate,
        },
        items,
        pairs,
        8,
    )
    receipts = time_suite(
        {"decide": lambda f: m.decide(f).value}, edges, expected[: len(edges)], 5
    )
    saved = time_suite(
        {
            "Django": stored(direct),
            "Decisionroom + Django": stored(m.evaluate),
            "Viewflow": native,
        },
        edges,
        expected[: len(edges)],
        3,
    )
    return {
        "cases": len(items),
        "saved_cases": len(edges),
        "counts": {k: expected.count(k) for k in labels},
        "pure": pure,
        "score": scores_out,
        "impact": impact,
        "changes": len(changes),
        "saved": saved,
        "receipts": receipts,
    }


assert __debug__
Path("results.json").write_text(
    json.dumps({d: run(d) for d in ("maintenance", "procurement")}, indent=2)
)
