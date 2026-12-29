import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, Inexact
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from decisionroom import DecisionTable, Matrix, otherwise, rule
from decisionroom.cli import main
from decisionroom.dmn import compatibility, export_context, export_dmn, load_context, load_dmn
from decisionroom.dsl import boolean
from decisionroom.examples import cases, example
from decisionroom.expressions import Expressions, call, ref
from decisionroom.reason import Diagram, minimum
from decisionroom.registry import Registry
from decisionroom.release import (
    BusinessCalendar,
    coverage_at_least,
    mutation_score_at_least,
    no_new_conflicts,
)


class Repairs(DecisionTable):
    urgent = boolean("urgent")
    stop = rule(urgent.is_(True), then="stop")
    usual = otherwise("go")


class Features(unittest.TestCase):
    def test_diagram(self):
        for domain in ("maintenance", "procurement"):
            m = Matrix(example(domain))
            self.assertIn("symbolic", m.capabilities)
            a = m.analyze()
            self.assertTrue(a.diagram.regions())
            self.assertFalse(a.redundant_rules)
            self.assertTrue(m.diff(a.simplify()).equivalent)
            session = m.session(next(cases(domain)))
            for f in cases(domain):
                self.assertEqual(session.patch(f), m.evaluate(f))
                self.assertEqual(a.diagram.evaluate(f), m.evaluate(f))
            self.assertEqual(session.decide(), m.decide(f))
            self.assertRaises(ValueError, session.patch, {list(f)[0]: False, list(f)[1]: 999})
            self.assertEqual(session.decide(), m.decide(f))
            session.update(**f)
            self.assertFalse(session.recomputed)
            self.assertRaises(ValueError, a.diagram.regions, 0)
            self.assertRaises(ValueError, Diagram, m, 1)

    def test_simplify(self):
        d = Repairs.build().document
        d["rules"][0]["when"] *= 2
        d["rules"].append(dict(d["rules"][0], name="copy"))
        a = Matrix(d).analyze()
        self.assertIn("copy", a.subsumed_rules)
        self.assertIn("copy", a.redundant_rules)
        self.assertEqual(len(a.simplify().document["rules"]), 2)
        d["rules"][0]["then"] = "go"
        self.assertRaises(ValueError, a.table.diff(Matrix(d)).prove_equivalent)

    def test_reason(self):
        m = Matrix(example("maintenance"))
        facts = next(cases("maintenance")) | {"urgent": True}
        out = m.decide(facts)
        self.assertEqual(out.replay(), out)
        self.assertTrue(out.why())
        self.assertTrue(out.why_not("quality"))
        self.assertTrue(out.how_to("quality"))
        self.assertEqual(out.minimal_evidence, {"urgent": True})
        self.assertEqual(len(out.irrelevant_facts), 4)
        self.assertEqual(m.questionnaire({}, {"urgent": 10})[-1], "urgent")
        self.assertRaises(ValueError, m.questionnaire, {}, {"urgent": 0})
        self.assertRaises(ValueError, minimum, m, facts, 0)

    def test_expressions(self):
        from dataclasses import dataclass

        @dataclass
        class Item:
            n: int

        n = ref("item.n")
        val = call("abs", n - 8)
        x = Expressions(derived={"size": val + val}, functions={"abs": abs})
        x.when("no", n < 1, then=0).when(
            "yes",
            n > 1,
            n >= 3,
            n <= 5,
            n.is_(4),
            n.is_not(1),
            ref("tags").contains("a"),
            then=ref("size") * ref("price").coalesce(Decimal("0.10")) / 2,
        )
        self.assertEqual(
            x.evaluate({"item": Item(4), "tags": ["a"], "price": None}), Decimal("0.4")
        )
        self.assertRaises(TypeError, bool, n)
        self.assertRaises(ValueError, ref, "_private")
        self.assertRaises(ValueError, Expressions().evaluate, {})
        self.assertRaises(ValueError, Expressions(derived={"x": ref("x")}).evaluate, {})
        for v, error in [
            (call("bad"), ValueError),
            (1.0, TypeError),
            (ref("f"), TypeError),
            (ref("n") / 3, Inexact),
        ]:
            self.assertRaises(
                error, Expressions().when("yes", then=v).evaluate, {"f": 1.0, "n": 1}
            )

    def test_dmn(self):
        d = example("maintenance")
        schema = {k: d[k] for k in ("fields", "domain", "version")}
        d["rules"][1]["when"] = [
            ["asset", "in", ["press", "pump"]],
            ["repairs", ">", 1],
            ["repairs", "<=", 4],
        ]
        d["rules"][0]["when"] = [["urgent", "!=", False]]
        m = Matrix(d)
        xml = export_context(route=m, backup=m)
        for other in load_context(xml, **schema).values():
            m.diff(other).prove_equivalent()
        self.assertRaises(ValueError, load_context, "<", **schema)
        self.assertFalse(compatibility("<", **schema)["supported"])
        for mode in ["collect", "sum", "count", "min", "max"]:
            d["mode"] = mode
            for j, row in enumerate(d["rules"]):
                row["then"] = j
            m = Matrix(d)
            xml = export_dmn(m, extended=True)
            self.assertTrue(compatibility(xml, **schema)["supported"])
            m.diff(load_dmn(xml, extended=True, **schema)).prove_equivalent()

    def test_registry(self):
        day = date(2026, 1, 5)
        self.assertEqual(
            BusinessCalendar(frozenset([day])).shift(day + timedelta(days=1), -1),
            date(2026, 1, 2),
        )
        now = datetime(2026, 1, 1, tzinfo=UTC)
        db = Registry(":memory:", reviewers=["alice"], operators=["bob"], clock=lambda: now)
        self.addCleanup(db.close)
        d = "maintenance"
        m = Matrix(example(d))
        f = next(cases(d))
        r = db.propose(m).require(
            no_new_conflicts(), coverage_at_least(1), mutation_score_at_least(0.95)
        )
        self.assertRaises(ValueError, r.submit, "author", "wrong", [(f, "wrong")])
        r.submit("author", "initial", [(f, m.evaluate(f))])
        db.approve(d, 3, "alice", "ok")
        r.activate("bob", "launch")
        db.schedule(d, 3, "bob", "baseline", start=day)
        before = now
        now += timedelta(days=1)
        doc = m.document
        doc["version"] = 4
        doc["rules"][3]["then"] = "manual"
        r = db.propose(Matrix(doc), m)
        self.assertTrue(r.shadow([f]))
        r.submit("author", "revise")
        self.assertRaises(ValueError, r.canary, "team", f, 50)
        db.approve(d, 4, "alice", "tested")
        self.assertEqual(r.canary("team", f, 0).value, "quality")
        self.assertEqual(r.canary("team", f, 100).value, "manual")
        self.assertRaises(ValueError, db.schedule, d, 4, "bob", "edit", start=day)
        db.schedule(d, 4, "bob", "edit", start=day, end=day + timedelta(days=1), replace=True)
        self.assertEqual(db.simulate(d, [(day, f)], known_at=before)[0].value, "quality")
        self.assertEqual(db.simulate(d, [(day, f)])[0].value, "manual")
        self.assertEqual(db.simulate(d, [(day + timedelta(days=1), f)])[0].value, "quality")
        self.assertRaises(
            ValueError, db.resolve, d, effective_on=day, known_at=datetime(2025, 1, 1)
        )
        self.assertRaises(LookupError, db.resolve, d, effective_on=day - timedelta(days=1))
        self.assertRaises(PermissionError, db.schedule, d, 4, "me", "edit", start=day)
        r.activate("bob", "live")
        self.assertRaises(ValueError, r.activate, "bob", "again")
        self.assertRaises(PermissionError, db.retire, d, 3, "me", "old")
        db.retire(d, 3, "bob", "old")
        self.assertRaises(ValueError, db.check_approval, d, 3)
        self.assertRaises(LookupError, db.resolve, d, effective_on=day + timedelta(days=1))

    def test_cli(self):
        with (
            TemporaryDirectory() as tmp,
            redirect_stderr(StringIO()),
            redirect_stdout(StringIO()) as out,
        ):
            with patch("decisionroom.studio.serve"):
                self.assertEqual(main(["studio"]), 0)
            self.assertEqual(main(["init", "maintenance"]), 0)
            path = Path(tmp) / "policy.json"
            path.write_text(out.getvalue())
            for action in ["inspect", "simplify", "export-tests", "test", "check"]:
                self.assertEqual(main([action, str(path)]), 0, action)
            self.assertEqual(main(["check", tmp]), 0)
            self.assertEqual(main(["diff", str(path), str(path)]), 0)
            data = Path(tmp) / "facts.json"
            data.write_text(json.dumps(next(cases("maintenance"))))
            for action in ["partial", "benchmark", "explain"]:
                self.assertEqual(main([action, str(path), str(data)]), 0, action)
            self.assertEqual(main(["check", tmp]), 2)

    def test_links(self):
        from decisionroom import Pipeline
        from decisionroom.dmn import export_pipeline, load_pipeline

        a = Repairs.build()
        b = Matrix(
            {
                "domain": "route",
                "version": 1,
                "fields": {"status": {"type": "category", "choices": ["go", "stop"]}},
                "mode": "first",
                "rules": [
                    {"name": "wait", "when": [["status", "==", "stop"]], "then": "hold"},
                    {"name": "ok", "when": [], "then": "pass"},
                ],
            }
        )
        pipeline = Pipeline(status=a, route=b)
        xml = export_pipeline(pipeline)
        schemas = {
            k: {name: m.document[name] for name in ("domain", "fields", "version")}
            for k, m in pipeline.steps.items()
        }
        self.assertEqual(
            load_pipeline(xml, schemas).decide({"urgent": True})["route"].value, "hold"
        )
        self.assertRaises(
            ValueError, load_pipeline, xml.replace('href="#', 'href="#bad'), schemas
        )
        self.assertRaises(ValueError, load_pipeline, "<", schemas)
        d = a.document
        d["mode"] = "unique"
        new = Matrix(d)
        self.assertFalse(a.analyze().review(new)["safe"])
        self.assertEqual(len(new.analyze().conflict_cores[0]["rules"]), 2)
