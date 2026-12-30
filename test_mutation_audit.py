from itertools import product
from unittest import TestCase

from decisionroom import Matrix
from decisionroom.testing import audit_mutations, extended_mutants


def square() -> Matrix:
    return Matrix(
        {
            "domain": "square",
            "version": 1,
            "mode": "first",
            "fields": {k: {"type": "integer", "min": 0, "max": 2} for k in "xy"},
            "rules": [
                {"name": "both", "when": [["x", ">=", 1], ["y", ">=", 1]], "then": 1},
                {"name": "default", "when": [], "then": 0},
            ],
        }
    )


class Audit(TestCase):
    def test_escape(self) -> None:
        m = square()
        suite = m.generate_tests().strengthen()
        self.assertEqual(len(suite.cases), 6)
        legacy = suite.mutations()
        self.assertEqual(
            legacy,
            {
                "killed": ["delete 0", "condition 0.0", "condition 0.1", "delete 1"],
                "equivalent": [],
                "survived": [],
                "score": 1.0,
            },
        )
        mutants = dict(extended_mutants(m))
        escaped = mutants["operator 0.1 =="]
        self.assertEqual(escaped.verify_cases(suite.cases), [])
        report = audit_mutations(suite)
        self.assertEqual(report["generated"], 21)
        self.assertEqual(len(mutants), 21)
        self.assertEqual(report["profile"], "extended-v1")
        self.assertEqual(suite.mutations(), legacy)
        self.assertEqual(report, audit_mutations(suite))
        witnesses = {s["mutation"]: s["witness"] for s in report["survived"]}
        self.assertEqual(witnesses["operator 0.1 =="], {"x": 1, "y": 2})
        self.assertIn("boundary 0.0 -1", mutants)
        self.assertIn("remove 0.1", mutants)
        self.assertIn("output 0", mutants)
        self.assertIn("default 1", mutants)
        self.assertIn("swap 0 1", mutants)
        points = [{"x": x, "y": y} for x, y in product(range(3), repeat=2)]
        killed = []
        equivalent = []
        for label, mutant in mutants.items():
            changed = []
            for p in points:
                expected = int(p["x"] >= 1 and p["y"] >= 1)
                try:
                    actual = mutant.evaluate(p)
                except ValueError:
                    actual = None
                if actual != expected:
                    changed.append(p)
            if label == "operator 0.1 ==":
                self.assertEqual(changed, [{"x": 1, "y": 2}, {"x": 2, "y": 2}])
            if not changed:
                equivalent.append(label)
            elif any(p in changed for p, _ in suite.cases):
                killed.append(label)
            else:
                self.assertIn(witnesses[label], changed)
        self.assertEqual(report["equivalent"], equivalent)
        self.assertEqual(report["killed"], killed)
        self.assertEqual(report["denominator"], 21 - len(equivalent))
        self.assertEqual(report["score"], len(killed) / report["denominator"])
        self.assertEqual(audit_mutations(suite, strengthen=True), report)
        self.assertTrue(escaped.verify_cases(suite.cases))
        self.assertEqual(audit_mutations(suite)["score"], 1.0)

    def test_bounds(self) -> None:
        suite = square().generate_tests()
        before = suite.cases.copy()
        for options in ({"limit": 20}, {"state_limit": 1}, {"limit": True}, {"state_limit": 0}):
            with self.assertRaises(ValueError):
                audit_mutations(suite, strengthen=True, **options)
            self.assertEqual(suite.cases, before)
        self.assertEqual(audit_mutations(suite, limit=21)["generated"], 21)
        suite.cases.append(({"x": 0, "y": 0}, 1))
        with self.assertRaises(ValueError):
            audit_mutations(suite)

    def test_equivalent(self) -> None:
        doc = square().document
        doc["mode"] = "count"
        doc["rules"] = doc["rules"][1:]
        report = audit_mutations(Matrix(doc).generate_tests())
        self.assertEqual(report["equivalent"], ["default 0"])
        self.assertEqual(report["denominator"], 0)
        self.assertIsNone(report["score"])

    def test_unordered(self) -> None:
        doc = square().document
        doc["fields"] = {
            "x": {"type": "boolean"},
            "y": {"type": "category", "choices": ["a", "b", "c"]},
        }
        doc["rules"][0]["when"] = [["x", "==", True], ["y", "in", ["a", "b"]]]
        m = Matrix(doc)
        edits = dict(extended_mutants(m))
        self.assertEqual(edits["invert 0.0"].evaluate({"x": False, "y": "a"}), 1)
        self.assertEqual(edits["member 0.1 0"].evaluate({"x": True, "y": "a"}), 0)
        self.assertEqual(edits["remove 0.1"].evaluate({"x": True, "y": "c"}), 1)
        self.assertFalse(any(label.startswith("boundary") for label in edits))

    def test_typed_edges(self) -> None:
        doc = square().document
        doc["fields"] = {
            "x": {"type": "date", "min": "2024-02-28", "max": "2024-03-01"},
            "y": {"type": "decimal", "min": "0.00", "max": "0.02", "scale": 2},
        }
        doc["rules"][0]["when"] = [["x", "==", "2024-02-29"], ["y", "<=", "0.00"]]
        doc["rules"][0]["then"] = "go"
        doc["rules"][1]["then"] = "hold"
        edits = dict(extended_mutants(Matrix(doc)))
        self.assertNotIn("boundary 0.1 -1", edits)
        self.assertIn("operator 0.0 >=", edits)
        p = {"x": "2024-02-29", "y": "0.01"}
        self.assertEqual(edits["boundary 0.1 +1"].evaluate(p), "go")
        self.assertEqual(edits["default 1"].evaluate(p), "hold!")
        p["y"] = "0.00"
        self.assertEqual(edits["swap 0 1"].evaluate(p), "hold")
        self.assertEqual(edits["output 0"].evaluate(p), "go!")
        p["x"] = "2024-03-01"
        self.assertEqual(edits["boundary 0.0 +1"].evaluate(p), "go")

    def test_shadow(self) -> None:
        doc = square().document
        doc["rules"].reverse()
        report = audit_mutations(Matrix(doc).generate_tests())
        self.assertIn("output 1", report["equivalent"])
        self.assertEqual(
            report["survived"], [{"mutation": "swap 0 1", "witness": {"x": 1, "y": 1}}]
        )
        self.assertEqual(report["denominator"], 3)

    def test_limit_before_construction(self) -> None:
        from unittest.mock import patch

        m = square()
        with patch("decisionroom.testing.Matrix", wraps=Matrix) as build:
            stream = extended_mutants(m, limit=1)
            self.assertEqual(next(stream)[0], "delete 0")
            with self.assertRaisesRegex(ValueError, "Mutation budget"):
                next(stream)
            self.assertEqual(build.call_count, 1)

    def test_unique(self) -> None:
        doc = square().document
        doc["mode"] = "unique"
        doc["fields"] = {"x": {"type": "boolean"}}
        doc["rules"][0]["when"] = [["x", "==", True]]
        doc["rules"][1]["when"] = [["x", "==", False]]
        suite = Matrix(doc).generate_tests()
        report = audit_mutations(suite)
        self.assertEqual(report["generated"], 11)
        self.assertEqual(report["equivalent"], ["swap 0 1"])
        self.assertEqual(report["denominator"], 10)
        self.assertEqual(report["score"], 1.0)
        self.assertIn("delete 0", report["killed"])
        self.assertIn("remove 1.0", report["killed"])
