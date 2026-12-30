"""Registry write controls must be explicit, including in SQLite's numeric-looking domains."""

from datetime import UTC, date, datetime
from unittest import TestCase

from decisionroom import Matrix
from decisionroom.registry import Registry


class Controls(TestCase):
    def setUp(self) -> None:
        self.db = Registry(
            ":memory:",
            reviewers=["r"],
            operators=["o"],
            clock=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        )
        self.addCleanup(self.db.close)
        for version in (1, 2):
            policy = Matrix(
                {
                    "domain": "1",
                    "version": version,
                    "mode": "first",
                    "fields": {"x": {"type": "boolean"}},
                    "rules": [{"name": "only", "when": [], "then": version}],
                }
            )
            self.db.submit(policy, "a", "submit")
            self.db.approve("1", version, "r", "ok")
        self.db.activate("1", 1, "o", "go", expected=None)
        self.day = date(2026, 1, 1)
        self.db.schedule("1", 1, "o", "initial", start=self.day)

    def test_domain(self) -> None:
        before = self.db.history("1")
        for key in (1, True, None, " "):
            with self.assertRaises(ValueError):
                self.db.current(key)
            with self.assertRaises(ValueError):
                self.db.history(key)
            with self.assertRaises(ValueError):
                self.db.get(key, 1)
            with self.assertRaises(ValueError):
                self.db.resolve(key, effective_on=self.day)
            with self.assertRaises(ValueError):
                self.db.activate(key, 2, "o", "go", expected=1)
        self.assertEqual(self.db.history("1"), before)
        self.assertIsNone(self.db.current("01"))

    def test_expected(self) -> None:
        before = self.db.history("1")
        for value in (True, 1.0, "1", 0):
            with self.assertRaises(ValueError):
                self.db.activate("1", 2, "o", "go", expected=value)
            self.assertEqual(self.db.history("1"), before)
        self.db.activate("1", 2, "o", "go", expected=1)
        self.assertEqual(self.db.current("1"), 2)

    def test_rollback(self) -> None:
        self.db.activate("1", 2, "o", "go", expected=1)
        before = self.db.history("1")
        for flag in ("false", "true", 1, 0, None, False):
            with self.assertRaises(ValueError):
                self.db.activate("1", 1, "o", "undo", expected=2, rollback=flag)
            self.assertEqual(self.db.history("1"), before)
        self.db.activate("1", 1, "o", "undo", expected=2, rollback=True)
        self.assertEqual(self.db.current("1"), 1)

    def test_replace(self) -> None:
        before = self.db.history("1")
        for flag in ("false", "true", 1, 0, None, False):
            with self.assertRaises(ValueError):
                self.db.schedule("1", 2, "o", "edit", start=self.day, replace=flag)
            self.assertEqual(self.db.history("1"), before)
        self.db.schedule("1", 2, "o", "edit", start=self.day, replace=True)
        self.assertEqual(self.db.resolve("1", effective_on=self.day).document["version"], 2)
