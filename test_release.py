import random
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from itertools import product
from pathlib import Path
from threading import Barrier

from decisionroom import Matrix
from decisionroom.dsl import Rules, boolean, calendar, category, integer, money
from decisionroom.examples import cases, example
from decisionroom.registry import Registry


def large(n=40):
    flags = [boolean("f" + str(i).zfill(2)) for i in range(n)]
    policy = Rules("checks", 1, *flags)
    for f in flags:
        policy.when(f.name, f.is_(True), then="high")
    return policy.when("Fallback", then="normal").build()


class Release(unittest.TestCase):
    def test_symbolic(self):
        m = large()
        report = m.check()
        self.assertEqual(report["cells"], 2**40)
        self.assertLess(report["states"], 1000)
        self.assertEqual(report["unreachable"], [])
        self.assertFalse(report["issues"])
        self.assertEqual(
            m.nearest(dict.fromkeys(m.document["fields"], True), "normal")["count"], 40
        )
        with self.assertRaises(ValueError):
            m.check(limit=10)

    def test_differential(self):
        rng = random.Random(806)
        space = [{"x": x, "y": y, "z": z} for x, y, z in product(range(5), range(5), range(5))]
        for mode in ("first", "unique", "collect", "sum", "count", "min", "max"):
            for _ in range(14):
                doc = {
                    "domain": "demo",
                    "version": 1,
                    "mode": mode,
                    "fields": {k: {"type": "integer", "min": 0, "max": 4} for k in "xyz"},
                    "rules": [
                        {
                            "name": str(i),
                            "when": [
                                [
                                    rng.choice("xyz"),
                                    rng.choice(["==", "!=", ">=", "<"]),
                                    rng.randrange(5),
                                ]
                                for j in range(rng.randrange(1, 4))
                            ],
                            "then": i,
                        }
                        for i in range(5)
                    ],
                }
                m = Matrix(doc)
                report = m.check()
                seen = set()
                issues = set()
                outputs = []
                for x in space:
                    hits = m._hits(x)
                    if not hits:
                        issues.add("gap")
                    if len(hits) > 1 and mode == "unique":
                        issues.add("overlap")
                    seen.update(r[0] for r in (hits[:1] if mode == "first" else hits))
                    if hits and (mode != "unique" or len(hits) == 1):
                        outputs.append((x, m._run(x)[0]))
                self.assertEqual(issues, {w["kind"] for w in report["issues"]})
                self.assertEqual(set(report["unreachable"]), set("01234") - seen)
                if not outputs:
                    continue
                start = rng.choice(space)
                target = rng.choice(outputs)[1]
                costs = [
                    (sum(x[k] != start[k] for k in x), sum(abs(x[k] - start[k]) for k in x))
                    for x, value in outputs
                    if value == target and x["z"] == start["z"]
                ]
                actual = m.nearest(start, target, locked=["z"])
                if not costs:
                    self.assertIsNone(actual)
                else:
                    self.assertEqual(min(costs), (actual["count"], actual["distance"]))
                    self.assertEqual(m.evaluate(actual["facts"]), target)

    def test_native(self):
        f = boolean("flag")
        n = integer("n", 0, 10)
        d = calendar("day", date(2025, 1, 1), date(2027, 1, 1))
        price = money("amount", Decimal("0"), Decimal("500"))
        vendor = category("vendor", "a", "b")
        m = (
            Rules("pilot", 1, f, n, d, price, vendor)
            .when(
                "A",
                f.is_(False),
                n >= 2,
                d < date(2026, 1, 1),
                price >= Decimal("1.50"),
                vendor.one_of("a", "b"),
                then="go",
            )
            .when("B", then="no")
            .build()
        )
        facts = {
            "flag": False,
            "n": 2,
            "day": date(2025, 12, 31),
            "amount": Decimal("1.49"),
            "vendor": "a",
        }
        self.assertEqual(m.nearest(facts, "go")["changed"], {"amount": ["1.49", "1.50"]})
        self.assertIsNone(m.nearest(facts, "go", locked=["amount"]))
        with self.assertRaises(TypeError):
            bool(n >= 1)
        with self.assertRaises(ValueError):
            Rules("test", 1, n, n)
        self.assertEqual(len(m.verify_cases([(facts, "go"), (facts, "no"), ({}, "no")])), 2)

    def test_edges(self):
        for domain in ("maintenance", "procurement"):
            m = Matrix(example(domain)).publish()
            rows = list(m.boundaries(next(cases(domain))))
            self.assertEqual(len({str(x) for x in rows}), len(rows))
            self.assertFalse(m.verify_cases((r, m.decide(r).value) for r in rows))
            self.assertEqual(
                {m.evaluate(r) for r in rows}, {r["then"] for r in m.document["rules"]}
            )

    def test_threshold_preview(self):
        rng = random.Random(730)
        for domain in ("maintenance", "procurement"):
            rows = list(cases(domain))
            m = Matrix(example(domain))
            snapshot = m.prepare(rows)
            for _ in range(50):
                draft = m.document
                draft["rules"][1]["when"][1][-1] = rng.randrange(5)
                draft["rules"][2]["when"][0][-1] = str(rng.randrange(749, 2002))
                draft["rules"][3]["when"][0][-1] = rng.choice(
                    ["2025-12-31", "2026-01-01", "2026-01-02"]
                )
                candidate = Matrix(draft).publish()
                want = m.impact(candidate, rows)
                self.assertEqual(snapshot.preview(candidate)["changes"], want)
                self.assertEqual(
                    snapshot.preview(candidate, incremental=False)["changes"], want
                )

    def test_batch(self):
        for domain in ("maintenance", "procurement"):
            rows = list(cases(domain))
            m = Matrix(example(domain))
            snap = m.prepare(iter(rows))
            self.assertEqual(list(m.batch(iter(rows))), [m.evaluate(r) for r in rows])
            self.assertEqual(snap.preview(m)["examined"], 0)
            for variant in ["change", "swap", "result", "condition", "insert", "mode"]:
                doc = m.document
                rules = doc["rules"]
                if variant == "change":
                    rules[2]["when"][0][-1] = "750.01" if domain == "maintenance" else "2000.01"
                if variant == "swap":
                    rules.reverse()
                if variant == "result":
                    rules[2]["then"] = "new"
                if variant == "insert":
                    rules.insert(0, {"name": "new", "when": [], "then": "new"})
                if variant == "condition":
                    rules[2]["when"] = []
                if variant == "mode":
                    doc["mode"] = "count"
                new = Matrix(doc).publish()
                self.assertEqual(snap.preview(new)["changes"], m.impact(new, rows))
            with self.assertRaises(ValueError):
                snap.preview(large(2))


class History(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "events.db"
        self.db = self.connect()
        self.addCleanup(self.db.close)
        self.d = "maintenance"
        self.db.submit(Matrix(example(self.d)), "ana", "seed")

    def connect(self):
        return Registry(self.path, reviewers={"ana", "leo", "sam"}, operators={"mia"}, quorum=2)

    def approve(self, v):
        for actor in ["leo", "sam"]:
            self.db.approve(self.d, v, actor, "ok")

    def test_rules(self):
        with self.assertRaises(PermissionError):
            self.db.approve(self.d, 3, "ana", "self")
        with self.assertRaises(PermissionError):
            self.db.approve(self.d, 3, "unknown", "ok")
        self.db.approve(self.d, 3, "leo", "ok")
        with self.assertRaises(ValueError):
            self.db.approve(self.d, 3, "leo", "again")
        with self.assertRaises(ValueError):
            self.db.activate(self.d, 3, "mia", "early", expected=None)
        with self.assertRaises(PermissionError):
            self.db.activate(self.d, 3, "leo", "no", expected=None)
        with self.assertRaises(ValueError):
            self.db.submit(Matrix(example(self.d)), "leo", "replace")
        for sql in [
            "DELETE FROM events",
            "UPDATE events SET actor='other'",
            "INSERT OR REPLACE INTO events SELECT * FROM events WHERE id=1",
        ]:
            with self.assertRaises(sqlite3.IntegrityError), self.db.db:
                self.db.db.execute(sql)
        self.assertEqual(len(self.db.history(self.d)), 2)

    def test_rollback(self):
        self.approve(3)
        self.db.activate(self.d, 3, "mia", "launch", expected=None)
        draft = self.db.get(self.d).document
        draft["version"] = 4
        draft["rules"][0]["then"] = "another"
        self.db.submit(Matrix(draft), "ana", "proposal")
        self.approve(4)
        self.db.activate(self.d, 4, "mia", "test", expected=3)
        with self.assertRaises(ValueError):
            self.db.activate(self.d, 3, "mia", "", expected=4, rollback=True)
        self.db.activate(self.d, 3, "mia", "restore", expected=4, rollback=True)
        reopened = self.connect()
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.current(self.d), 3)
        self.assertEqual(reopened.get(self.d, 4).document, draft)
        self.assertEqual(reopened.history(self.d)[-1]["action"], "rollback")

    def test_race(self):
        self.approve(3)
        self.db.submit(Matrix(example(self.d) | {"version": 4}), "ana", "second")
        self.approve(4)
        barrier = Barrier(2)

        def worker(v):
            db = self.connect()
            try:
                barrier.wait(5)
                db.activate(self.d, v, "mia", "deploy", expected=None)
                return True
            except ValueError:
                return False
            finally:
                db.close()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(worker, [3, 4])), 1)
        self.assertIn(self.db.current(self.d), [3, 4])
