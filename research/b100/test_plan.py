import json
from contextlib import redirect_stdout
from io import StringIO
from unittest import TestCase
from unittest.mock import patch

from . import campaign
from .campaign import break_even, estimate, gil, guard, main, one, rotate, schedule, summarize
from .prepare import authoring
from .worker import threads


class Plan(TestCase):
    def test_schedule(self) -> None:
        for group, size in (
            ("wire", 9),
            ("normalized", 9),
            ("phases", 2),
            ("threads", 5),
            ("scale", 12),
        ):
            jobs = schedule(group, "maintenance")
            self.assertEqual(len(set(jobs)), size)
            self.assertEqual(rotate(jobs, 1)[-1], jobs[0])
        with self.assertRaises(ValueError):
            schedule("unlimited", "maintenance")
        self.assertIn("enabled", gil())

    def test_caps(self) -> None:
        with (
            patch("pathlib.Path.read_text", return_value="wrong"),
            self.assertRaises(RuntimeError),
        ):
            guard()
        with self.assertRaises(NotImplementedError):
            threads("compiled", "maintenance", 5, False, False)
        with (
            patch.object(campaign, "guard", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            one(("cold", "standard", "maintenance"), 11, "default")

    def test_math(self) -> None:
        self.assertEqual(break_even(10, 8, 5), 107)
        self.assertIsNone(break_even(10, 5, 5))
        self.assertIsNone(estimate([]))
        self.assertEqual(summarize([{"status": "blocked"}])["batch_ns"], {})
        self.assertTrue(authoring()["diagnostic"])

    def test_plan_only(self) -> None:
        output = StringIO()
        with (
            patch("sys.argv", ["plan", "normalized", "maintenance"]),
            patch.object(campaign, "guard"),
            patch.object(campaign, "manifest", return_value={}),
            patch.object(campaign, "one", side_effect=AssertionError),
            redirect_stdout(output),
        ):
            main()
        records = json.loads(output.getvalue())["report"]["records"]
        self.assertEqual(len(records), 27)
        self.assertEqual({r["status"] for r in records}, {"unrun"})

    def test_bounded_dispatch(self) -> None:
        from unittest.mock import AsyncMock

        with (
            patch(
                "research.b100.worker.asyncio.wait",
                new_callable=AsyncMock,
                return_value=(set(), {1}),
            ) as wait,
            patch("asyncio.BaseEventLoop.run_in_executor"),
            self.assertRaises(TimeoutError),
        ):
            threads("compiled", "maintenance", 2, True, True)
        self.assertEqual(wait.await_count, 20)
