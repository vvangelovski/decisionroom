from datetime import UTC, date, datetime, timedelta
from unittest import TestCase

from .adapter import Pipeline, Registry, facts, matrix
from .toolkit import (
    Exhausted,
    Output,
    Point,
    Policy,
    Row,
    boundaries,
    contradictions,
    delta,
    dependencies,
    domain,
    edits,
    minimum,
    overlaps,
    redundant,
    retune,
    summary,
    values,
)

default = Row("default", (), 0)


def risk(n: int) -> Policy:
    return (Row("risk", ((0, ">=", n),), 1), default)


def block(p: Point, r: Output) -> int:
    return int(r == 1 and p[1] == 0)


class PolicyStudy(TestCase):
    def test_minimum(self) -> None:
        space = domain(3)
        rows = (
            Row("zero", ((0, "==", 0),), 1),
            Row("one", ((0, "==", 1),), 1),
            Row("broad", ((0, "<=", 1),), 1),
            default,
        )
        gold = (1, 1, 0)
        self.assertEqual(values(rows, space), gold)
        self.assertEqual(minimum(rows, space, 53), [rows[2:]])
        with self.assertRaises(Exhausted):
            minimum(rows, space, 52)
        m = matrix(rows, (3,))
        greedy = m.analyze().simplify()
        names = [r["name"] for r in greedy.document["rules"]]
        self.assertEqual(names, ["zero", "one", "default"])
        for engine in (m, greedy, matrix(rows[2:], (3,))):
            self.assertEqual(tuple(engine.evaluate({"x": i}) for i in range(3)), gold)
        self.assertEqual(
            delta(space, gold, values((*rows[:-1], Row("wrong", (), 1)), space)), [((2,), 0, 1)]
        )
        duplicate = (Row("A", ((0, "==", 1),), 1), Row("B", ((0, "==", 1),), 1), default)
        self.assertEqual(minimum(duplicate, space), [(duplicate[0], default), duplicate[1:]])
        print("110  greedy", names, "exact broad + default, 53 candidates")

    def test_conditions(self) -> None:
        space = domain(3)
        with self.assertRaises(Exhausted):
            contradictions(((0, "==", 1),) * 9, space)
        with self.assertRaises(Exhausted):
            minimum((default,) * 9, space)
        term = (0, ">=", 1)
        repeated = (Row("guard", (term, term), 1), default)
        self.assertEqual(redundant(repeated, space), [("guard", 0), ("guard", 1)])
        self.assertEqual(
            delta(
                space, values(repeated, space), values((Row("guard", (), 1), default), space)
            ),
            [((0,), 0, 1)],
        )
        simple = matrix(repeated, (3,)).analyze().simplify()
        self.assertEqual(len(simple.document["rules"][0]["when"]), 1)
        impossible = ((0, ">=", 2), (0, "<=", 1), (0, ">=", 0))
        self.assertEqual(contradictions(impossible, space), [impossible[:2]])
        rows = (Row("empty", impossible, 1), *risk(1), Row("late", (term,), 2))
        a = matrix(rows, (3,)).analyze()
        self.assertEqual(a.unreachable_rules, ["empty", "late"])
        self.assertEqual(contradictions(rows[-1].terms, space), [])
        self.assertIn("late", a.subsumed_rules)
        self.assertNotIn("empty", a.subsumed_rules)
        pairs = overlaps(rows, space)
        self.assertEqual(
            pairs,
            {("risk", "default"): (1,), ("risk", "late"): (1,), ("default", "late"): (1,)},
        )
        cores = matrix(rows, (3,), mode="unique").analyze().conflict_cores
        self.assertEqual(len(cores), 1)
        core = cores[0]
        self.assertIn(core["rules"], pairs)
        self.assertIn(core["facts"]["x"], (1, 2))
        print("x >= 2 contradicts x <= 1. Late is feasible but shadowed. UNIQUE pairs", pairs)

    def test_edits(self) -> None:
        space = domain(4, 2, 2)
        pair = Row("pair", ((1, "==", 1), (2, "==", 1)), 1)
        rows = (risk(3)[0], pair, default)
        gold = (0, 0, 0, 1) * 3 + (1,) * 4
        self.assertEqual(values(rows, space), gold)
        mutant = (Row("high", ((0, ">", 3),), 1), pair, default)
        self.assertEqual(
            [p for p, _, _ in delta(space, gold, values(mutant, space))],
            [(3, 0, 0), (3, 0, 1), (3, 1, 0)],
        )
        m = matrix(rows, (4, 2, 2), "xyz")
        seed = (0, 0, 0)
        self.assertEqual(edits(space, gold, seed, 1)[0], (3, 0, 0))
        self.assertEqual(edits(space, gold, seed, 1, distance_first=True)[0], (0, 1, 1))
        with self.assertRaises(Exhausted):
            edits(space, gold, seed, 1, limit=15)
        with self.assertRaisesRegex(ValueError, "budget"):
            m.nearest(facts("xyz", seed), 1, limit=1)
        keys = "xyz"
        for p in space:
            for target in (0, 1):
                for locks in ((), (0,), (0, 1)):
                    locked = [keys[i] for i in locks]
                    ranked = edits(space, gold, p, target, locks)
                    answer = m.nearest(facts(keys, p), target, locked=locked)
                    self.assertEqual(
                        answer["facts"] if answer else None,
                        facts(keys, ranked[0]) if ranked else None,
                    )
                    by_distance = edits(space, gold, p, target, locks, distance_first=True)
                    suggestions = m.alternatives(
                        facts(keys, p), target, locked=locked, count=16
                    )
                    self.assertEqual(
                        [s["facts"] for s in suggestions], [facts(keys, q) for q in by_distance]
                    )
        edges = boundaries(space, gold)
        self.assertEqual([sum(i == axis for i, _, _ in edges) for axis in range(3)], [3, 3, 3])
        probes = {tuple(f[k] for k in keys) for f in m.boundaries(facts(keys, seed))}
        self.assertTrue({(x, 0, 0) for x in range(4)} <= probes)
        self.assertTrue(probes <= set(space))
        missed = [(p, q) for _, p, q in edges if not {p, q} <= probes]
        self.assertTrue(missed)
        print(
            "Nearest 300 vs least distance 011. Adjacent transitions",
            len(edges),
            "missing an endpoint",
            len(missed),
            missed[0],
        )

    def test_changes(self) -> None:
        space = domain(3, 2)
        past = risk(2)
        new = risk(1)
        old_values = values(past, space)
        new_values = values(new, space)
        self.assertEqual(old_values, (0, 0, 0, 0, 1, 1))
        self.assertEqual(new_values, (0, 0, 1, 1, 1, 1))
        self.assertEqual(retune(past, space, (1, 0), 1, block), [(new, ())])
        self.assertEqual(retune(past, space, (1, 1), 1, block), [])
        self.assertEqual(retune(past, space, (0, 0), 1, block), [(risk(0), ((1, 0),))])
        with self.assertRaises(Exhausted):
            retune(past, space, (1, 0), 1, block, limit=2)
        review = matrix((Row("hold", ((0, "==", 1), (1, "==", 0)), 1), default), (2, 2), "re")
        stages = [matrix(p, (3,), version=i) for i, p in enumerate((past, new), 1)]
        results = []
        for stage, expected in zip(stages, (old_values, new_values), strict=True):
            pipe = Pipeline(r=stage, decision=review)
            self.assertEqual(pipe.diagram(), (("r", "decision"),))
            self.assertEqual(pipe.inputs, {"x", "e"})
            trace = [pipe.decide(facts("xe", p)) for p in space]
            self.assertEqual(tuple(t["r"].value for t in trace), expected)
            final = tuple(t["decision"].value for t in trace)
            self.assertEqual(
                final, tuple(block(p, r) for p, r in zip(space, expected, strict=True))
            )
            results.append(final)
        self.assertEqual(delta(space, *results), [((1, 0), 0, 1)])
        self.assertEqual(delta(space, old_values, new_values), [((1, 0), 0, 1), ((1, 1), 0, 1)])
        self.assertNotEqual(results[1], new_values)
        with self.assertRaisesRegex(ValueError, "Forward"):
            Pipeline(decision=review, r=stages[0])
        self.assertEqual(set(dependencies(space, new_values)), {0})
        self.assertEqual(set(dependencies(space, results[1])), {0, 1})
        forced = tuple(block(p, r) for p, r in zip(space, values(risk(0), space), strict=True))
        self.assertEqual(set(dependencies(space, forced)), {1})
        names = ("x", "exempt")
        report = summary("Block", names, space, *results)
        self.assertEqual(report, "Block changed on 1 of 6 inputs.\n  x=1, exempt=0  0 → 1")
        print(summary("Risk", names, space, old_values, new_values))
        print(report)

    def test_history(self) -> None:
        now = datetime(2026, 1, 5, tzinfo=UTC)
        store = Registry(":memory:", reviewers=["r"], operators=["o"], clock=lambda: now)
        self.addCleanup(store.close)
        for i in (1, 2):
            store.submit(matrix(risk(3 - i), (3,), version=i), "a", "proposal")
            store.approve("study", i, "r", "approved")
        start = date(2026, 1, 1)
        day = timedelta(days=1)
        store.schedule("study", 1, "o", "initial", start=start)
        before = now
        now += day
        store.schedule(
            "study", 2, "o", "adjust", start=start + day, end=start + 2 * day, replace=True
        )
        records = [(start + i * day, {"x": x}) for i in range(3) for x in range(3)]
        old, new = (
            [r.value for r in store.simulate("study", records, known_at=cutoff)]
            for cutoff in (before, now)
        )
        self.assertEqual(old, [0, 0, 1] * 3)
        self.assertEqual(new, [0, 0, 1, 0, 1, 1, 0, 0, 1])
        self.assertEqual([i for i in range(9) if old[i] != new[i]], [4])
        self.assertNotEqual(old, new)
        print(
            summary(
                "Jan 6 correction",
                ("January day", "x"),
                tuple((d.day, f["x"]) for d, f in records),
                tuple(old),
                tuple(new),
            )
        )

    def test_blind_spot(self) -> None:
        space = domain(3, 3)

        def quadrant(xop: str, yop: str) -> Policy:
            return (Row("both", ((0, xop, 1), (1, yop, 1)), 1), default)

        rows = quadrant(">=", ">=")
        gold = (0, 0, 0, 0, 1, 1, 0, 1, 1)
        self.assertEqual(values(rows, space), gold)
        m = matrix(rows, (3, 3), "xy")
        cases = m.generate_tests().cases
        self.assertTrue(cases)
        for f, v in cases:
            self.assertEqual(v, gold[3 * f["x"] + f["y"]])
        for mutant, lost in (
            (quadrant("==", "=="), [(1, 2), (2, 1), (2, 2)]),
            (quadrant(">=", "=="), [(1, 2), (2, 2)]),
        ):
            model = matrix(mutant, (3, 3), "xy")
            self.assertEqual(model.verify_cases(cases), [])
            self.assertEqual([p for p, _, _ in delta(space, gold, values(mutant, space))], lost)
            self.assertEqual(m.diff(model).changed, len(lost))
            self.assertEqual(model.evaluate({"x": 1, "y": 2}), 0)

        def either(x: int, y: int) -> Policy:
            return (risk(x)[0], Row("other", ((1, ">=", y),), 1), default)

        choices = retune(either(2, 2), space, (1, 1), 1, lambda p, v: v)
        self.assertCountEqual(choices, [(either(1, 2), ((1, 0),)), (either(2, 1), ((0, 1),))])
        print(
            "Seed suite",
            len(cases),
            "cases. y == 1 mutant survives but fails at (1,2). Two tied one-edit policies.",
        )
