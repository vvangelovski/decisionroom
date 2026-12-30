import json
from hashlib import sha256
from typing import Any
from unittest import TestCase

from .adapter import Matrix, roundtrip, table
from .oracle import CASES, Facts, Rows, hits, route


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
        self.assertEqual(
            scan(rows, c.space()), [m.analyze().simplify().evaluate(f) for f in c.space()]
        )
        incomplete = rows[:-1]
        bad = table(c, 1, incomplete, "unique")
        groups = {"gap": [], "overlap": []}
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
