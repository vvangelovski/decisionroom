from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from unittest import TestCase

from research.policy.oracle import problems

from .choices import Request, check_minimum, evidence, explain, minimum, model, solve, verify

p = problems[-1]
base = Request(p, p.points()[0], 1)
blocked = replace(base, locks=("x", "y"))


def examples() -> str:
    maintenance, procurement, _ = problems
    return (
        "\n\n".join(
            [
                explain(Request(maintenance, maintenance.points()[0], "safety"), ("urgent",)),
                explain(Request(procurement, procurement.points()[0], "director")),
                explain(blocked),
                explain(replace(base, target=True)),
            ]
        )
        + "\n"
    )


class Choices(TestCase):
    def test_constraints(self) -> None:
        for problem in problems:
            for start in (problem.points()[0], problem.points()[-1]):
                for target in problem.targets:
                    q = Request(problem, start, target, (problem.lock,))
                    self.assertTrue(verify(q, solve(q, nearest=True), True))
                    for d in ("increase", "decrease"):
                        r = replace(
                            q,
                            costs={problem.directional: 3},
                            directions={problem.directional: d},
                        )
                        self.assertTrue(verify(r, solve(r)))
        for bad in (
            replace(base, locks=("bad",)),
            replace(base, costs={"x": True}),
            replace(base, start={**base.start, "y": False}),
            replace(base, directions={"x": "up"}),
        ):
            with self.assertRaises(ValueError):
                solve(bad)
        self.assertEqual(solve(blocked).status, "impossible")
        self.assertTrue(verify(blocked, solve(blocked)))
        self.assertEqual(solve(blocked, 31).status, "inconclusive")
        self.assertFalse(verify(blocked, solve(blocked, 31)))
        self.assertEqual(solve(replace(base, target=True)).status, "impossible")

    def test_corruption(self) -> None:
        a = solve(base)
        self.assertTrue(verify(base, a))
        self.assertEqual(a.rows[0]["cost"], 2)
        b = solve(base, nearest=True)
        self.assertEqual(b.rows[0]["distance"], 3)
        self.assertFalse(verify(base, replace(b, rows=({**b.rows[0], "distance": 1},)), True))
        edit: Mapping[str, object]
        for edit in (
            {"cost": 0},
            {"changed": {}},
            {"receipt": {**a.rows[0]["receipt"], "value": True}},
            {"receipt": {**a.rows[0]["receipt"], "matches": []}},
        ):
            self.assertFalse(
                verify(base, replace(a, rows=({**a.rows[0], **edit}, *a.rows[1:])))
            )
        self.assertFalse(verify(blocked, a))
        i = next(
            i
            for i, (left, r) in enumerate(zip(a.rows, a.rows[1:], strict=False))
            if (left["cost"], left["count"]) == (r["cost"], r["count"])
        )
        self.assertFalse(
            verify(
                base, replace(a, rows=a.rows[:i] + a.rows[i : i + 2][::-1] + a.rows[i + 2 :])
            )
        )

    def test_evidence(self) -> None:
        for problem in problems:
            for start in (problem.points()[0], problem.points()[-1]):
                q = Request(problem, start, problem.targets[0], costs={problem.directional: 2})
                for weighted in (True, False):
                    self.assertTrue(check_minimum(q, minimum(q, weighted), weighted))
        end = replace(base, start=p.points()[-1], costs={"x": 5})
        self.assertIn(("w", "x"), evidence(end))
        self.assertEqual(minimum(end), (("x",),))
        self.assertEqual(minimum(end, True), (("y", "z"),))
        tie = replace(end, costs={"x": 2})
        self.assertEqual(minimum(tie, True), (("x",), ("y", "z")))
        self.assertFalse(check_minimum(tie, (("x",),), True))
        m = model(p)
        self.assertEqual(m.questionnaire({}, end.costs)[0], "y")
        self.assertEqual(m.questionnaire({"y": 1}, end.costs)[0], "z")

    def test_snapshot(self) -> None:
        self.assertEqual(examples(), Path(__file__).with_name("routes.txt").read_text())
        self.assertNotIn("urgent", examples())
        self.assertNotIn("True", examples().split("\n\n")[0])
        self.assertNotIn("x=", explain(blocked, ("x",)))
