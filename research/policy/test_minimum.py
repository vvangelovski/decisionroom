from dataclasses import replace
from itertools import product
from math import prod
from unittest import TestCase

from .adapter import build
from .exact import Key, Plan, Row, Table, apply, cost, keys, minimize, observe, points


def flat(t: Table, expected: tuple[Key, ...]) -> tuple[Plan, ...]:
    """Second enumeration for hand keys, without using solver evaluation."""
    width = sum(1 + len(r.tests) for r in t.rows)
    if width > 12 or len(t.axes) > 6 or prod(n for _, n in t.axes) > 32:
        raise ValueError("outside independent check")
    valid = []
    for mask in range(1, 1 << width):
        offset = 0
        kept = []
        for i, row in enumerate(t.rows):
            js = tuple(j for j in range(len(row.tests)) if mask & (2 << (offset + j)))
            if mask & (1 << offset):
                kept.append((i, js))
            elif js:
                break
            offset += 1 + len(row.tests)
        else:
            outcomes: list[Key] = []
            for p in product(*(range(n) for _, n in t.axes)):
                hits = []
                for i, js in kept:
                    matches = True
                    for j in js:
                        axis, op, n = t.rows[i].tests[j]
                        x = p[axis]
                        matches &= {
                            "==": x == n,
                            "!=": x != n,
                            "<": x < n,
                            ">": x > n,
                            "<=": x <= n,
                            ">=": x >= n,
                        }[op]
                    if matches:
                        hits.append(t.rows[i].result)
                if not hits:
                    outcomes.append(("gap", None))
                elif t.mode == "unique" and len(hits) != 1:
                    outcomes.append(("overlap", None))
                else:
                    outcomes.append(("str" if isinstance(hits[0], str) else "int", hits[0]))
            if tuple(outcomes) == expected:
                valid.append(((len(kept), mask.bit_count() - len(kept)), tuple(kept)))
    optimum = min(valid)[0]
    return tuple(sorted(plan for size, plan in valid if size == optimum))


def rule(name: str, op: str, n: int) -> Row:
    return Row(name, ((0, op, n),), 1)


a = rule("a", "==", 0)
b = rule("b", "==", 1)
wide = rule("wide", "<=", 1)
fallback = Row("other", (), 0)
trap = Table("trap", (("x", 3),), "first", (a, b, wide, fallback))


class Minimum(TestCase):
    def test_exact(self) -> None:
        cases: list[tuple[str, str, tuple[Row, ...], tuple[str | int | None, ...]]] = [
            ("trap", "first", trap.rows, (1, 1, 0)),
            ("tie", "first", (a, replace(a, name="dup"), fallback), (1, 0, 0)),
            ("typed", "first", (wide, Row("text", (), "1")), (1, 1, "1")),
            ("priority", "first", (a, replace(wide, result=0), Row("rest", (), 1)), (1, 0, 1)),
            (
                "contradiction",
                "first",
                (Row("none", ((0, "<", 1), (0, ">", 1)), 1), fallback),
                (0, 0, 0),
            ),
            ("partition", "unique", (wide, Row("last", ((0, "==", 2),), 0)), (1, 1, 0)),
            ("invalid", "unique", (a, wide), (None, 1, None)),
            ("gap", "first", (wide,), (1, 1, None)),
        ]
        for name, mode, rows, expected in cases:
            t = replace(trap, domain=name, mode=mode, rows=rows)
            gold = tuple(
                (type(v).__name__, v)
                if v is not None
                else ("overlap" if i == 0 else "gap", None)
                for i, v in enumerate(expected)
            )
            self.assertEqual(keys(t), gold)
            result = minimize(t)
            self.assertEqual(result.status, "optimal")
            self.assertEqual(result.winners, flat(t, gold))
            chosen = result.winners[0]
            m = build(t)
            best = apply(t, chosen)
            reduced = build(best)
            self.assertTrue(m.diff(reduced).equivalent)
            for k in ("domain", "version", "mode", "fields"):
                self.assertEqual(m.document[k], reduced.document[k])
            self.assertEqual(
                [r["name"] for r in reduced.document["rules"]],
                [rows[i].name for i, _ in chosen],
            )
            trace = []
            for p in points(t):
                f = {"x": p[0]}
                if observe(t, p)[1:] != observe(best, p)[1:]:
                    trace.append(p[0])
                for model, table in ((m, t), (reduced, best)):
                    outcome, names, selected = observe(table, p)
                    if outcome[1] is None:
                        with self.assertRaises(ValueError):
                            model.evaluate(f)
                    else:
                        receipt = model.decide(f)
                        self.assertEqual((type(receipt.value).__name__, receipt.value), outcome)
                        self.assertEqual((receipt.matches, receipt.selected), (names, selected))
            greedy = None
            if None in expected:
                with self.assertRaises(ValueError):
                    m.analyze().simplify()
            else:
                g = m.analyze().simplify()
                greedy = (
                    len(g.document["rules"]),
                    sum(len(r["when"]) for r in g.document["rules"]),
                )
                self.assertGreaterEqual(greedy, cost(chosen))
                self.assertEqual([g.evaluate({"x": i}) for i in range(3)], list(expected))
                for model, version in ((g, 2), (reduced, 1)):
                    self.assertEqual(model.document["version"], version)
                    for key in ("fields", "domain", "mode"):
                        self.assertEqual(model.document[key], m.document[key])
            if name == "trap":
                self.assertEqual((cost(chosen), greedy, trace), ((2, 1), (3, 2), [0, 1]))
            if name == "tie":
                self.assertEqual(len(result.winners), 2)
            print(
                name,
                result.candidates,
                chosen,
                len(result.winners),
                "greedy",
                greedy,
                "trace",
                trace,
            )

    def test_controls(self) -> None:
        self.assertEqual(minimize(trap, 52).status, "inconclusive")
        self.assertEqual(minimize(trap, 53).candidates, 53)
        self.assertEqual(minimize(replace(trap, mode="collect")).status, "unsupported")
        self.assertEqual(minimize(replace(trap, axes=(("x", 33),))).winners, ())
        self.assertEqual(
            minimize(
                replace(trap, rows=tuple(Row(str(i), a.tests * 6, 1) for i in range(6)))
            ).status,
            "inconclusive",
        )
        self.assertNotEqual(keys(trap), keys(replace(trap, rows=(fallback, wide))))
        self.assertFalse(
            build(trap)
            .diff(build(replace(trap, rows=(replace(wide, result="1"), fallback))))
            .equivalent
        )

    def test_axes(self) -> None:
        t = Table(
            "pair",
            (("x", 2), ("y", 2)),
            "first",
            (Row("both", ((0, ">=", 1), (1, "!=", 0), (1, ">", 0)), 1), fallback),
        )
        gold: tuple[Key, ...] = tuple(("int", v) for v in (0, 0, 0, 1))
        result = minimize(t)
        self.assertEqual(keys(t), gold)
        self.assertEqual(result.winners, flat(t, gold))
        self.assertEqual(len(result.winners), 2)
        self.assertEqual(result.winners[0], ((0, (0, 1)), (1, ())))
        self.assertNotEqual(keys(apply(t, ((0, (0,)), (1, ())))), gold)
        greedy = build(t).analyze().simplify()
        for p in points(t):
            f = {"x": p[0], "y": p[1]}
            self.assertEqual(greedy.evaluate(f), int(p == (1, 1)))
            for plan in result.winners:
                self.assertEqual(build(apply(t, plan)).evaluate(f), int(p == (1, 1)))
        with self.assertRaises(ValueError):
            flat(replace(t, rows=t.rows * 3), gold)
        print("pair", result.candidates, result.winners)
