import json
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from typing import Any
from unittest import TestCase

from .adapter import Calendar, Matrix, Registry, dmn, reason, roundtrip, table
from .oracle import CASES, Case, Facts, Rows, certificates, failed, hits, ranked, route


def scan(rows: Rows, space: list[Facts]) -> list[str | None]:
    return [route(rows, f) for f in space]


def digest(data: object) -> str:
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Study(TestCase):
    def test_routes(self) -> None:
        for c in CASES:
            space = c.space()
            evidence: dict[str, Any] = {}
            for v in (1, 2):
                rows = c.rules(v)
                expected = scan(rows, space)
                self.assertEqual(expected, [c.routes.split()[int(i)] for i in c.keys[v - 1]])
                m = table(c, v, rows)
                analysis = m.analyze()
                self.assertFalse(analysis.report["issues"])
                simple = analysis.simplify()
                reverse = m.document
                reverse["fields"] = dict(reversed(reverse["fields"].items()))
                other = Matrix(reverse)
                for equivalent in (m, simple, other):
                    self.assertTrue(m.diff(equivalent).equivalent)
                session = m.session(space[-1])
                engines = [m, m.compiled(), analysis.diagram, simple, roundtrip(m), other]
                previous = space[-1]
                for f, y in zip(space, expected, strict=True):
                    with self.subTest(domain=c.domain, version=v, facts=f):
                        for engine in engines:
                            self.assertEqual(engine.evaluate(f), y, type(engine))
                        self.assertEqual(
                            session.patch({k: x for k, x in f.items() if x != previous[k]}), y
                        )
                        self.assertEqual(session.decide().value, y)
                        previous = f
                self.structure(rows, m, space)
                mutant = table(c, v, (rows[1], rows[0], *rows[2:]))
                killed = [i for i, f in enumerate(space) if mutant.evaluate(f) != expected[i]]
                self.assertTrue(killed, c.domain)
                evidence[str(v)] = [m.document, expected, killed[0], simple.document]
            old, new = (table(c, v, c.rules(v)) for v in (1, 2))
            delta = old.diff(new)
            changed = [
                i for i, f in enumerate(space) if route(c.rules(1), f) != route(c.rules(2), f)
            ]
            self.assertEqual(
                [i for i, f in enumerate(space) if old.evaluate(f) != new.evaluate(f)], changed
            )
            self.assertEqual(
                (delta.total, delta.changed, delta.equivalent), (12, len(changed), False)
            )
            self.assertEqual(sum(r["size"] for r in delta.regions), len(changed))
            for r in delta.regions:
                w = r["witness"]
                self.assertIn(space.index(w), changed)
                self.assertEqual(
                    [r["before"], r["after"]], [("ok", route(c.rules(v), w)) for v in (1, 2)]
                )
            print(
                c.domain,
                changed,
                "swap",
                evidence["1"][2],
                evidence["2"][2],
                digest([evidence, delta.regions]),
            )

    def structure(self, rows: Rows, m: Any, space: list[Facts]) -> None:
        a = m.analyze()
        winners = {hits(rows, f)[0] for f in space}

        self.assertEqual(a.unreachable_rules, [r[0] for r in rows if r[0] not in winners])
        self.assertEqual(
            a.redundant_rules,
            [
                r[0]
                for i, r in enumerate(rows)
                if scan(rows[:i] + rows[i + 1 :], space) == scan(rows, space)
            ],
        )

    def test_invalid(self) -> None:
        c = CASES[0]
        rows = c.rules(1)
        shadow = (*rows, ("duplicate", rows[0][1], "wrong"))
        m = table(c, 1, shadow)
        self.structure(shadow, m, c.space())
        self.assertEqual(m.analyze().unreachable_rules, ["duplicate"])
        simple = m.analyze().simplify()
        self.assertLess(len(simple.document["rules"]), len(shadow))
        self.assertEqual(scan(rows, c.space()), [simple.evaluate(f) for f in c.space()])
        incomplete = rows[:-1]
        bad = table(c, 1, incomplete, "unique")
        groups: dict[str, list[Facts]] = {"gap": [], "overlap": []}
        for f in c.space():
            h = hits(incomplete, f)
            if len(h) == 1:
                self.assertEqual(bad.evaluate(f), route(incomplete, f))
            else:
                groups["gap" if not h else "overlap"].append(f)
                with self.assertRaises(ValueError):
                    bad.evaluate(f)
        issues = bad.check()["issues"]
        self.assertCountEqual([i["kind"] for i in issues], list(groups))
        for i in issues:
            self.assertIn(i["facts"], groups[i["kind"]])
            self.assertEqual(i["rules"], hits(incomplete, i["facts"]))
        print("invalid", digest([groups, issues]))

    def test_advice(self) -> None:
        c = CASES[0]
        rows = c.rules(1)
        m = table(c, 1, rows)
        space = c.space()
        evidence: list[object] = []
        ties = 0
        for f in space:
            out = m.decide(f)
            h = hits(rows, f)
            self.assertEqual(
                out.why(), f"Matched {', '.join(h)}. Applied {h[0]} → {route(rows, f)}"
            )
            sufficient = certificates(rows, space, f)
            best = out.minimal_evidence
            self.assertEqual(best, sufficient[0])
            self.assertTrue(all(len(best) <= len(option) for option in sufficient))
            self.assertEqual(set(out.irrelevant_facts), set(f) - set(best))
            for k in best:
                self.assertNotIn({i: v for i, v in best.items() if i != k}, sufficient)
            evidence.append([best, sufficient])
            for target in [*c.routes.split(), "missing"]:
                why = [
                    {"rule": r[0], "failed": failed(r, f), "selected": r[0] == h[0]}
                    for r in rows
                    if r[2] == target
                ]
                self.assertEqual(out.why_not(target), why)
                for locked in ((), (c.a,)):
                    costs = {c.b: 2}
                    gold = ranked(rows, space, f, target, locked, costs)
                    ties += int(len({p[:2] for p in gold}) < len(gold))
                    suggestions = out.how_to(target, locked=locked, costs=costs, count=3)
                    actual = [
                        (s["cost"], s["count"], tuple(s["facts"][k] for k in sorted(f)))
                        for s in suggestions
                    ]
                    self.assertEqual(actual, gold[:3])
                    for s in suggestions:
                        self.assertEqual(
                            s["changed"],
                            {k: [x, s["facts"][k]] for k, x in f.items() if x != s["facts"][k]},
                        )
                    evidence.append([why, actual])
        self.assertGreater(ties, 0)
        self.assertEqual(m.alternatives(space[-1], "inspect", locked=(c.a,)), [])
        self.assertTrue(m.alternatives(space[-1], "inspect"))
        self.assertEqual(m.alternatives(space[2], "inspect", costs={c.b: 2})[0]["cost"], 2)
        self.assertNotEqual(
            ranked(rows, space, space[2], "inspect", (), {}),
            ranked(rows, space, space[2], "inspect", (), {c.b: 2}),
        )
        self.assertEqual(m.questionnaire({}, {c.a: 5})[-1], c.a)
        print("advice", ties, digest(evidence))

    def test_limits(self) -> None:
        c = CASES[0]
        m = table(c, 1, c.rules(1))
        n = table(c, 2, c.rules(2))
        f = c.space()[0]
        operations: tuple[Callable[[], object], ...] = (
            lambda: m.diff(n, limit=1),
            lambda: m.partial({}, limit=1),
            lambda: reason.Diagram(m, 1),
            lambda: reason.minimum(m, f, 1),
            lambda: m.alternatives(f, "inspect", limit=1),
        )
        for operation in operations:
            with self.assertRaisesRegex(ValueError, "budget exceeded"):
                operation()

    def test_history(self) -> None:
        now = datetime(2024, 3, 5, tzinfo=UTC)
        db = Registry(":memory:", reviewers=["r"], operators=["o"], clock=lambda: now)
        self.addCleanup(db.close)
        c = CASES[0]
        d = c.domain
        leap = date(2024, 2, 29)
        day = timedelta(days=1)
        for v in (1, 2):
            db.submit(table(c, v, c.rules(v)), "a", "proposal")
            db.approve(d, v, "r", "approved")
        db.schedule(d, 1, "o", "prior", start=leap - day, end=leap + 2 * day)
        before = now
        now += day
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            db.schedule(d, 2, "o", "collision", start=leap)
        db.schedule(d, 2, "o", "correction", start=leap, end=leap + day, replace=True)
        records = [(leap + i * day, c.space()[4]) for i in (-1, 0, 1)]
        trace = []
        for cutoff, gold in ((before, ["run"] * 3), (now, ["run", "inspect", "run"])):
            results = db.simulate(d, records, known_at=cutoff)
            self.assertEqual([x.value for x in results], gold)
            self.assertEqual([x.replay().value for x in results], gold)
            trace.append(gold)
        self.assertNotEqual(trace[1], ["run", "inspect", "inspect"])
        self.assertNotEqual(trace[0], trace[1])
        for offset in (-2, 2):
            with self.assertRaises(LookupError):
                db.resolve(d, effective_on=leap + offset * day)
        holiday = leap + day
        cal = Calendar(frozenset([holiday]))
        monday = date(2024, 3, 4)
        self.assertEqual(cal.shift(leap, 1), monday)
        self.assertEqual(cal.shift(monday, -1), leap)
        self.assertNotEqual(Calendar(frozenset()).shift(leap, 1), monday)
        print("history", digest(trace))

    def test_dmn(self) -> None:
        c = CASES[0]
        rows: Rows = (
            ("on", ((c.a, "==", True),), "hold"),
            ("off", ((c.a, "==", False),), "go"),
        )
        m = table(c, 1, rows, "unique")
        restored = roundtrip(m)
        self.assertEqual(restored.document["mode"], "unique")
        self.assertNotEqual(restored.document["rules"][0]["name"], "on")
        self.assertEqual([restored.evaluate(f) for f in c.space()], scan(rows, c.space()))
        with self.assertRaisesRegex(ValueError, "FIRST and UNIQUE"):
            dmn.export_dmn(table(c, 1, rows, "collect"))
        with self.assertRaisesRegex(ValueError, "Unsupported unary"):
            dmn.export_dmn(table(c, 1, (("on", rows[0][1] * 2, "hold"), rows[1])))
        with self.assertRaisesRegex(ValueError, "Unsupported hit policy"):
            dmn.load_dmn(
                dmn.export_dmn(m).replace('hitPolicy="UNIQUE"', 'hitPolicy="ANY"'),
                fields=m.document["fields"],
                domain=c.domain,
                version=1,
            )

    def test_challenges(self) -> None:
        c = CASES[0]
        f = c.space()[-1]
        for joint in (True, False):
            tests = c.rules(1)[1][1]
            rows: Rows = (
                ("a", ((c.a, "==", True),), "yes"),
                ("b", tests if joint else tests[:1], "yes"),
                ("fallback", (), "no"),
            )
            m = table(c, 1, rows)
            shortest = m.decide(f).minimal_evidence
            options = certificates(rows, c.space(), f)
            singletons = [x for x in options if len(x) == 1]
            self.assertEqual(shortest, singletons[0])
            greedy = f.copy()
            for k in f:
                trial = {i: x for i, x in greedy.items() if i != k}
                if trial in options:
                    greedy = trial
            if joint:
                self.assertEqual(singletons, [{c.a: True}])
                self.assertEqual(greedy, {c.b: True, c.q: 2})
            else:
                self.assertCountEqual(singletons, [{c.a: True}, {c.b: True}])
                omitted = ({c.a, c.b} - set(shortest)).pop()
                self.assertIn(omitted, m.decide(f).irrelevant_facts)
                self.assertIn({omitted: True}, options)
        renamed = Case(c.domain, "z", "a", "m", c.routes, c.pattern, c.keys)
        mapped = [table(renamed, v, renamed.rules(v)) for v in (1, 2)]
        self.assertEqual(mapped[0].diff(mapped[1]).changed, 1)
        for v, model in enumerate(mapped, 1):
            points = renamed.space()
            expected = scan(c.rules(v), c.space())
            diagram = model.analyze().diagram
            self.assertEqual([diagram.evaluate(x) for x in points], expected)
            self.assertEqual([model.evaluate(x) for x in points], expected)
            crossed = [model.evaluate(x | {"a": x["z"], "z": x["a"]}) for x in points]
            self.assertNotEqual(crossed, expected)

    def test_typed(self) -> None:
        dates = ["2024-02-28", "2024-02-29"]
        cents = ["0.00", "0.01"]
        labels = ["-", "A&B"]
        m = Matrix(
            {
                "domain": "claim",
                "version": 1,
                "mode": "first",
                "fields": {
                    "day": {"type": "date", "min": dates[0], "max": dates[1]},
                    "amount": {"type": "decimal", "min": cents[0], "max": cents[1], "scale": 2},
                    "label": {"type": "category", "choices": labels},
                },
                "rules": [
                    {
                        "name": "special",
                        "when": [
                            ["day", "==", dates[1]],
                            ["amount", ">=", cents[1]],
                            ["label", "==", labels[1]],
                        ],
                        "then": 7,
                    },
                    {"name": "default", "when": [], "then": -1},
                ],
            }
        )
        doc = m.document
        doc["rules"][0]["when"][1][1] = ">"
        mutant = Matrix(doc)
        points = [
            {"day": d, "amount": n, "label": k} for d in dates for n in cents for k in labels
        ]
        gold = [-1] * 7 + [7]
        for engine in (m, roundtrip(m), m.compiled(), m.analyze().diagram):
            actual = [engine.evaluate(f) for f in points]
            self.assertTrue(all(type(x) is int for x in actual))
            self.assertEqual(actual, gold)
        self.assertEqual(
            [i for i, f in enumerate(points) if mutant.evaluate(f) != gold[i]], [7]
        )
        print("typed", digest([points, gold]))
