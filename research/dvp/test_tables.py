from dataclasses import replace
from unittest import TestCase

from research.policy.adapter import build
from research.policy.exact import Row, apply
from research.policy.test_minimum import a, fallback, trap, wide

from .tables import certify, compare, optimize, replay


class Tables(TestCase):
    def test_trap(self) -> None:
        for audit in (False, True):
            s = optimize(trap, 53, audit)
            self.assertTrue(certify(trap, s, audit))
            self.assertEqual(len(s.winners[0]), 4 if audit else 2)
            self.assertFalse(certify(trap, replace(s, winners=()), audit))
            self.assertFalse(certify(trap, replace(s, candidates=52), audit))
            self.assertEqual(optimize(trap, 52, audit).status, "inconclusive")
        self.assertEqual(len(build(trap).analyze().simplify().document["rules"]), 3)
        t = apply(trap, optimize(trap).winners[0])
        self.assertEqual(compare(trap, t).status, "equivalent")
        proof = compare(trap, t, audit=True)
        self.assertEqual(proof.summary(), {"trace": 2, "same": 1})
        self.assertEqual(proof.events[0][1][1:], (("a", "wide", "other"), ("a",)))
        self.assertEqual(proof.events[0][2][1:], (("wide", "other"), ("wide",)))
        self.assertEqual(len(proof.explanations()), 2)
        self.assertIn("selected ('a',)", proof.explanations()[0])
        self.assertIn("selected ('wide',)", proof.explanations()[0])
        self.assertFalse(replay(trap, t, proof, True, 2))
        self.assertTrue(replay(trap, t, proof, True))
        self.assertFalse(replay(trap, t, proof))

    def test_duplicates(self) -> None:
        t = replace(trap, rows=(a, replace(a, name="dup"), fallback))
        s = optimize(t)
        self.assertEqual(s.winners, (((0, (0,)), (2, ())), ((1, (0,)), (2, ()))))
        self.assertTrue(certify(t, s))
        self.assertFalse(certify(t, replace(s, winners=s.winners[:1])))
        u = replace(t, mode="unique")
        v = replace(u, rows=u.rows[:2])
        proof = compare(u, v, audit=True)
        self.assertEqual(proof.events[0][2], (("overlap", None), ("a", "dup"), ()))
        self.assertEqual(proof.events[1][2], (("gap", None), (), ()))
        self.assertTrue(replay(u, v, proof, True))
        self.assertTrue(certify(v, optimize(v, audit=True), True))

    def test_versions(self) -> None:
        t = replace(trap, axes=(("x", 3), ("y", 2)), rows=(wide, fallback))
        u = replace(t, axes=t.axes[::-1], rows=(Row("wide", ((1, "<=", 1),), 1), fallback))
        self.assertEqual(compare(t, u, 6, True).summary(), {"same": 6})
        for v in (
            replace(u, rows=u.rows[::-1]),
            replace(u, rows=(replace(u.rows[0], result="1"), fallback)),
        ):
            proof = compare(t, v)
            self.assertEqual(proof.summary(), {"outcome": 4, "same": 2})
            self.assertEqual(proof.witness(), proof.events[0])
            self.assertEqual(proof.events[0][0], (0, 0))
            self.assertTrue(replay(t, v, proof))
            for bad in (
                replace(proof, status="equivalent"),
                replace(proof, events=proof.events[::-1]),
                replace(proof, events=proof.events[:-1]),
            ):
                self.assertFalse(replay(t, v, bad))
            self.assertEqual(compare(t, v, 5).status, "inconclusive")
            self.assertFalse(replay(t, v, compare(t, v, 5)))

    def test_validation(self) -> None:
        large = replace(
            trap, rows=(replace(a, tests=a.tests * 6), replace(wide, tests=wide.tests * 5))
        )
        self.assertEqual(optimize(large).status, "inconclusive")
        with self.assertRaises(ValueError):
            optimize(trap, -1)
        for t in (
            replace(trap, mode="collect"),
            replace(trap, rows=(a, a)),
            replace(trap, axes=(("x", 33),)),
            replace(trap, rows=(Row("bad", ((0, "in", 0),), 1),)),
        ):
            with self.assertRaises(ValueError):
                optimize(t)
        for t in (
            replace(trap, domain="other"),
            replace(trap, mode="unique"),
            replace(trap, axes=(("x", 4),)),
        ):
            with self.assertRaises(ValueError):
                compare(trap, t)
