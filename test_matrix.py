import json
import random
import unittest
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from decisionroom import Matrix
from decisionroom.examples import cases, example
from decisionroom.matrix import MODES
from decisionroom.studio import simulate


class TestMatrix(unittest.TestCase):
    def setUp(self):
        self.doc = example("maintenance")
        self.facts = next(cases("maintenance"))
        self.m = Matrix(self.doc).publish()

    def test_types(self):
        @dataclass
        class Job:
            urgent: bool
            repairs: int
            inspection: date
            cost: Decimal
            asset: str

        j = Job(False, 1, date(2026, 1, 1), Decimal("750.00"), "pump")
        self.assertEqual(self.m.evaluate(j), "quality")
        self.assertEqual(self.m.decide(j).evidence["facts"]["cost"], "750.00")
        for key, value in [
            ("cost", 750.00),
            ("cost", "NaN"),
            ("cost", "0.001"),
            ("cost", "-1"),
            ("inspection", "2026-02-29"),
            ("urgent", 1),
            ("repairs", True),
            ("asset", "x"),
            ("repairs", 101),
        ]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.m.evaluate({**self.facts, key: value})
        for bad in [{}, {**self.facts, "extra": True}]:
            with self.assertRaises(ValueError):
                self.m.evaluate(bad)

    def test_receipts(self):
        for domain in ("maintenance", "procurement"):
            m = Matrix(example(domain))
            for row in cases(domain):
                d = m.decide(row)
                self.assertEqual(m.evaluate(row), d.value)
                self.assertEqual(m.replay(json.loads(json.dumps(d.evidence))), d)
                tampered = d.evidence
                tampered["policy"]["version"] += 1
                with self.assertRaises(ValueError):
                    m.replay(tampered)

    def test_first(self):
        self.doc["rules"].clear()
        d = self.m.decide({**self.facts, "urgent": True})
        self.assertEqual(d.selected, ("Immediate review",))
        self.assertIn("Standard", d.matches)
        self.assertIn("safety", d.explain())

    def test_coverage(self):
        self.doc["rules"].pop()
        self.doc["mode"] = "unique"
        m = Matrix(self.doc)
        report = m.check()
        self.assertEqual({e["kind"] for e in report["issues"]}, {"gap", "overlap"})
        for issue in report["issues"]:
            with self.assertRaises(ValueError):
                m.evaluate(issue["facts"])
        with self.assertRaises(ValueError):
            m.publish()
        with self.assertRaises(ValueError):
            m.check(limit=1)

    def test_unique(self):
        self.doc["mode"] = "unique"
        self.doc["rules"] = [
            {"name": str(b), "when": [["urgent", "==", b]], "then": int(b)}
            for b in (False, True)
        ]
        m = Matrix(self.doc).publish()
        self.assertEqual(m.evaluate(self.facts), 0)
        self.assertEqual(m.evaluate({**self.facts, "urgent": True}), 1)

    def test_shadow(self):
        self.doc["rules"].reverse()
        self.assertEqual(len(Matrix(self.doc).check()["unreachable"]), 4)

    def test_strategies(self):
        for i, row in enumerate(self.doc["rules"]):
            row["then"] = i
        for mode, want in [
            ("first", 3),
            ("collect", (3, 4)),
            ("sum", 7),
            ("min", 3),
            ("max", 4),
            ("count", 2),
        ]:
            m = Matrix({**self.doc, "mode": mode}).publish()
            self.assertEqual(m.evaluate(self.facts), want)
            self.assertEqual(m.decide(self.facts).value, want)

    def test_signed_decimals(self):
        self.doc["fields"]["cost"]["min"] = "-1000.00"
        self.doc["rules"][2]["when"][0][-1] = "-0.01"
        m = Matrix(self.doc).publish()
        row = {**self.facts, "cost": "-0.01", "inspection": "2024-02-29"}
        self.assertEqual(m.decide(row).evidence["facts"]["cost"], "-0.01")
        self.assertIn("Threshold", m.decide(row).matches)

    def test_diff(self):
        self.doc["rules"][2]["when"][0][-1] = "750.01"
        self.doc["version"] += 1
        changes = self.m.impact(Matrix(self.doc), cases("maintenance"))
        self.assertEqual(len(changes), 14)
        self.assertEqual(simulate({"draft": self.doc, "facts": self.facts})["changes"], 14)
        with self.assertRaises(ValueError):
            self.m.comparator(Matrix(example("procurement")))

    def test_bad_schema(self):
        with self.assertRaises(ValueError):
            Matrix({**self.doc, "mode": "sum"})
        self.doc["rules"][1]["when"][0][1] = ">"
        with self.assertRaises(ValueError):
            Matrix(self.doc)

    def test_index_differential(self):
        rng = random.Random(481)
        for mode in MODES:
            for _ in range(20):
                rules = []
                for i in range(15):
                    op = rng.choice(["==", "!=", "in", ">=", "<=", ">", "<"])
                    v = rng.sample(range(50), 5) if op == "in" else rng.randrange(50)
                    tests = [["x", op, v], ["y", "in", rng.sample(list("abc"), 2)]]
                    rules.append({"name": str(i), "when": tests, "then": rng.randint(-20, 20)})
                doc = {
                    "domain": "test",
                    "mode": mode,
                    "version": 1,
                    "fields": {
                        "x": {"type": "integer", "min": 0, "max": 49},
                        "y": {"type": "category", "choices": list("abc")},
                    },
                    "rules": rules,
                }
                m = Matrix(doc)
                for x in range(50):
                    for y in "abc":
                        facts = {"x": x, "y": y}
                        try:
                            want = m._run(m._encode(facts))[0]
                        except ValueError:
                            with self.assertRaises(ValueError):
                                m.evaluate(facts)
                        else:
                            self.assertEqual(m.evaluate(facts), want)
