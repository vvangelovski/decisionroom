"""Run generated, trusted rules only. Each adapter receives the same five integers."""

import json
import statistics
from datetime import date
from decimal import Decimal
from pathlib import Path
from random import Random
from time import perf_counter_ns
from types import SimpleNamespace

import pyDMNrules
import rule_engine
from business_rules.engine import run_all
from business_rules.variables import numeric_rule_variable
from durable.lang import m, post, ruleset, when_all
from lxml import etree
from SpiffWorkflow.bpmn.script_engine.python_engine import PythonScriptEngine
from SpiffWorkflow.dmn.engine.DMNEngine import DMNEngine
from SpiffWorkflow.dmn.parser.DMNParser import DMNParser

from decisionroom import Matrix
from decisionroom.dmn import export_dmn, load_dmn
from decisionroom.examples import cases, example

keys = ["flagged", "quantity", "cents", "days", "kind"]
ns = "https://www.omg.org/spec/DMN/20191111/MODEL/"


def engines(domain):
    buy = domain == "procurement"
    limit = 200000 if buy else 75000
    labels = ["director", "finance", "manager"] if buy else ["safety", "quality", "manager"]
    a, b, c = labels
    spec = example(domain)
    fields = {
        k: {"type": "integer", "min": lo, "max": hi}
        for k, lo, hi in zip(
            keys, [0, 0, 0, -3000, 0], [1, 100, 9999999999, 4000, 2], strict=True
        )
    }
    conditions = [
        [["flagged", "==", 1]],
        [["kind", "==", 0], ["quantity", "<" if buy else ">=", 2]],
        [["cents", ">=", limit]],
        [["days", "<", 0]],
        [],
    ]
    spec["fields"] = fields
    for r, tests in zip(spec["rules"], conditions, strict=True):
        r["when"] = tests
    matrix = Matrix(spec).publish()

    def manual(d):
        if d["flagged"] or (
            d["kind"] == 0 and (d["quantity"] < 2 if buy else d["quantity"] >= 2)
        ):
            return a
        return b if d["cents"] >= limit or d["days"] < 0 else c

    expr = rule_engine.Rule(
        f'(flagged == 1 or (kind == 0 and quantity {"<" if buy else ">="} 2)) ? "{a}" : ((cents >= {limit} or days < 0) ? "{b}" : "{c}")'
    )

    def variable(k):
        @numeric_rule_variable
        def read(self):
            return self.row[k]

        return read

    variables = type("Variables", (), {k: variable(k) for k in keys})()

    class Output:
        def choose(self, label):
            self.result = label

    action = Output()
    ops = {"==": "equal_to", ">=": "greater_than_or_equal_to", "<": "less_than"}
    rules = [
        {
            "conditions": {
                "all": [{"name": k, "operator": ops[op], "value": v} for k, op, v in r["when"]]
            },
            "actions": [{"name": "choose", "params": {"label": r["then"]}}],
        }
        for r in spec["rules"][:-1]
    ]

    def business(row):
        variables.row = row
        action.result = c
        run_all(rules, variables, action, stop_on_first_trigger=True)
        return action.result

    with ruleset(domain):
        risk = m.quantity < 2 if buy else m.quantity >= 2
        safe = m.quantity >= 2 if buy else m.quantity < 2
        other = (m.flagged == 0) & ((m.kind != 0) | safe)

        @when_all((m.flagged == 1) | ((m.kind == 0) & risk))
        def severe(ctx):
            ctx.s.route = a

        @when_all(other & ((m.cents >= limit) | (m.days < 0)))
        def escalate(ctx):
            ctx.s.route = b

        @when_all(other & (m.cents < limit) & (m.days >= 0))
        def ordinary(ctx):
            ctx.s.route = c

    def durable(row):
        return post(domain, row.copy())["route"]

    text = export_dmn(matrix)
    assert matrix.diff(load_dmn(text, fields=fields, domain=domain, version=3)).equivalent
    Path(domain + ".dmn").write_text(text)
    engine = pyDMNrules.DMN()
    status = engine.useXML(text)
    assert not status, status

    def dmn(row):
        status, result = engine.decide(row.copy())
        assert not status, status
        return result["Result"]["route"]

    parser = DMNParser(None, etree.fromstring(text.encode()), {"dmn": ns})
    parser.parse()
    spiff = DMNEngine(parser.decision.decisionTables[0])
    task = SimpleNamespace(workflow=SimpleNamespace(script_engine=PythonScriptEngine()))

    def spiff_run(row):
        task.data = row.copy()
        return spiff.result(task)["route"]

    return {
        "Python": manual,
        "Decisionroom": matrix.evaluate,
        "Compiled": matrix.compiled().evaluate,
        "rule-engine": expr.evaluate,
        "business-rules": business,
        "durable_rules": durable,
        "pyDMNrules": dmn,
        "SpiffWorkflow": spiff_run,
    }


def run(domain):
    methods = engines(domain)
    doc = example(domain)
    matrix = Matrix(doc).publish()
    rows = []
    expected = []
    for facts in cases(domain):
        flag, count, amount, when, cat = facts.values()
        kinds = list(doc["fields"].values())[-1]["choices"]
        values = [
            int(flag),
            count,
            int(Decimal(amount) * 100),
            (date.fromisoformat(when) - date(2026, 1, 1)).days,
            kinds.index(cat),
        ]
        rows.append(dict(zip(keys, values, strict=True)))
        expected.append(matrix.evaluate(facts))
    rng = Random(204)
    for _ in range(162):
        row = dict(
            zip(
                keys,
                [
                    rng.randrange(2),
                    rng.randrange(10),
                    rng.randrange(400000),
                    rng.randrange(-500, 500),
                    rng.randrange(3),
                ],
                strict=True,
            )
        )
        rows.append(row)
        expected.append(methods["Python"](row))
    Path("jvm").mkdir(exist_ok=True)
    Path("jvm/" + domain + ".csv").write_text(
        "".join(
            ",".join(map(str, [*row.values(), v])) + "\n"
            for row, v in zip(rows, expected, strict=True)
        )
    )
    names = list(methods)
    raw = {name: [] for name in names}
    for i in range(len(names) + 1):
        for name in names[i:] + names[:i]:
            f = methods[name]
            start = perf_counter_ns()
            out = [f(row) for row in rows]
            us = (perf_counter_ns() - start) / 1000 / len(rows)
            assert out == expected, (
                name,
                next((d, x, y) for d, x, y in zip(rows, out, expected, strict=True) if x != y),
            )
            if i:
                raw[name].append(round(us, 4))
            else:
                print(domain, name, round(us, 2), flush=True)
    return {k: {"median_us": statistics.median(v), "samples_us": v} for k, v in raw.items()}


if __name__ == "__main__":
    assert __debug__
    Path("contest.json").write_text(
        json.dumps({d: run(d) for d in ("maintenance", "procurement")}, indent=2)
    )
