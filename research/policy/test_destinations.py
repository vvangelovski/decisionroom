import json
from hashlib import sha256
from unittest import TestCase

from .adapter import limited_evidence, narrow, synthetic
from .oracle import Rank, problems, rank, smallest


class Destinations(TestCase):
    def test_all(self) -> None:
        for problem in problems:
            m = (
                synthetic()
                if problem.name == "synthetic"
                else narrow(problem.name, problem.axes)
            )
            space = problem.points()
            self.assertEqual(len(space), 32)
            digest = sha256()
            weights = {problem.lock: 3, problem.directional: 2}
            queries = ties = empty = destinations = 0
            for start in space:
                value = problem.answer(start)
                self.assertEqual(m.evaluate(start), value)
                certificate = smallest(problem, space, start)
                decision = m.decide(start)
                self.assertEqual(decision.minimal_evidence, certificate)
                self.assertEqual(set(decision.irrelevant_facts), set(start) - set(certificate))
                digest.update(json.dumps([start, value, certificate], sort_keys=True).encode())
                for target in problem.targets:
                    for lock in ((), (problem.lock,)):
                        gold = rank(problem, space, start, target, lock, {}, {})
                        near = m.nearest(start, target, locked=lock)
                        if not gold:
                            self.assertIsNone(near)
                        else:
                            if near is None:
                                self.fail("missing reachable destination")
                            p = near["facts"]
                            self.assertIn(
                                Rank(near["distance"], near["count"], problem.coordinates(p)),
                                gold,
                            )
                            self.assertEqual(
                                (near["count"], near["distance"]),
                                min((r.count, r.cost) for r in gold),
                            )
                            self.assertEqual(m.replay(near["receipt"]).value, target)
                            self.assertEqual(near["receipt"]["facts"], p)
                            self.assertEqual(problem.answer(p), target)
                            self.assertEqual(
                                near["changed"],
                                {k: [start[k], v] for k, v in p.items() if v != start[k]},
                            )
                        directions = (
                            {
                                problem.directional: (
                                    "increase" if problem.name != "procurement" else "decrease"
                                )
                            }
                            if lock
                            else {}
                        )
                        costs = weights if lock else {}
                        ranked = rank(problem, space, start, target, lock, costs, directions)
                        suggestions = m.alternatives(
                            start,
                            target,
                            locked=lock,
                            costs=costs,
                            directions=directions,
                            count=32,
                        )
                        top = m.alternatives(
                            start,
                            target,
                            locked=lock,
                            costs=costs,
                            directions=directions,
                            count=3,
                        )
                        self.assertEqual(top, suggestions[:3])
                        queries += 1
                        empty += int(not ranked)
                        ties += int(len({(r.cost, r.count) for r in ranked}) < len(ranked))
                        actual = []
                        for s in suggestions:
                            end = s["facts"]
                            actual.append(Rank(s["cost"], s["count"], problem.coordinates(end)))
                            self.assertEqual(
                                s["changed"],
                                {k: [start[k], v] for k, v in end.items() if v != start[k]},
                            )
                            self.assertEqual(m.replay(s["receipt"]).value, target)
                            self.assertEqual(s["receipt"]["facts"], end)
                            self.assertEqual(problem.answer(end), target)
                        self.assertEqual(actual, ranked, (problem.name, start, target, lock))
                        if value == target:
                            self.assertEqual(suggestions[0]["facts"], start)
                        destinations += len(actual)
                        digest.update(repr((target, lock, actual)).encode())
            self.assertGreater(ties, 0)
            self.assertGreater(empty, 0)
            print(
                problem.name,
                "queries",
                queries,
                "empty",
                empty,
                "with ties",
                ties,
                "destinations",
                destinations,
                digest.hexdigest(),
            )

    def test_controls(self) -> None:
        p = problems[-1]
        space = p.points()
        start = space[0]
        m = synthetic()
        gold = rank(p, space, start, 1, (), {}, {})
        self.assertEqual(gold[0], Rank(2, 2, (0, 0, 1, 1)))
        wrong = min(gold, key=lambda v: (v.count, v.cost))
        self.assertEqual(wrong.coords, (0, 3, 0, 0))
        self.assertNotEqual(wrong, gold[0])
        self.assertEqual(
            m.alternatives(start, 1, count=1)[0]["facts"], {"w": 0, "x": 0, "y": 1, "z": 1}
        )
        self.assertEqual(rank(p, space, start, 1, ("x", "y"), {}, {}), [])
        self.assertEqual(m.alternatives(start, 1, locked=("x", "y")), [])
        self.assertEqual(
            m.alternatives(start, 1, directions={"x": "decrease"}, locked=("y",)), []
        )
        # A faulty reference using Python numeric equality would admit the Boolean target.
        bool_target: object = True
        self.assertTrue(any(p.answer(f) == bool_target for f in space))
        self.assertTrue(gold)  # ignoring both locks falsely reports a solution
        self.assertNotEqual(rank(p, space, start, 1, (), {"x": 3}, {}), gold)
        for target in (True, 1.0, "1", 9):
            self.assertEqual(rank(p, space, start, target, (), {}, {}), [])
            self.assertIsNone(m.nearest(start, target))
            self.assertEqual(m.alternatives(start, target), [])
        with self.assertRaisesRegex(ValueError, "budget"):
            m.alternatives(start, 1, limit=1)
        with self.assertRaisesRegex(ValueError, "budget"):
            m.nearest(start, 1, limit=1)
        with self.assertRaisesRegex(ValueError, "budget"):
            limited_evidence(m, start)
        with self.assertRaises(ValueError):
            m.alternatives(start, 1, costs={"x": 0})

    def test_greedy(self) -> None:
        p = problems[-1]
        space = p.points()
        m = synthetic()
        start = space[-1]
        supplied: dict[str, object] = {}
        while questions := m.questionnaire(supplied, {"x": 5}):
            k = questions[0]
            supplied[k] = start[k]
        self.assertEqual(supplied, {"y": 1, "z": 1})
        self.assertEqual(smallest(p, space, start), {"x": 3})
        self.assertEqual(m.decide(start).minimal_evidence, {"x": 3})
        self.assertNotEqual(p.answer(start), p.answer(space[0]))
        self.assertEqual({p.answer(f) for f in space if f["y"] == 1}, {0, 1})
