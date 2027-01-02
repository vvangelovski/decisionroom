import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from campaign import CAP, batch, pack, read, run, save
from trials import check, trial

from decisionroom.matrix import Matrix


class Smoke(unittest.TestCase):
    def test_reduced_tie(self) -> None:
        table = Matrix(
            {
                "domain": "tie",
                "mode": "first",
                "version": 1,
                "fields": {k: {"type": "boolean"} for k in ("points", "bonus")},
                "rules": [
                    {"name": k, "when": [[k, "==", True]], "then": "win"}
                    for k in ("points", "bonus")
                ]
                + [{"name": "else", "when": [], "then": "lose"}],
            }
        )
        answers = table.alternatives({"points": False, "bonus": False}, "win", count=2)
        self.assertCountEqual(
            [(r["cost"], r["facts"]) for r in answers],
            [(1, {"points": False, "bonus": True}), (1, {"points": True, "bonus": False})],
        )
        self.assertEqual(len(trial(86, 17)["evidence"]["best"]), 2)

    def test_false_outputs(self) -> None:
        with self.assertRaises(AssertionError):
            check(True, 1, "typed")
        with (
            patch.object(Matrix, "evaluate", return_value="wrong"),
            self.assertRaises(AssertionError),
        ):
            trial(1, 17)

    def test_replay_forged(self) -> None:
        with TemporaryDirectory() as d:
            root = Path(d)
            rows = batch(0)
            rows[3]["evidence"]["minimum"] = 2
            save(root / "0001.json", pack(0, rows))
            with self.assertRaises(AssertionError):
                run(root, 1, 1, True, False)
            with self.assertRaises(ValueError):
                run(root, 1, 1, False, False)

    def test_resume(self) -> None:
        with TemporaryDirectory() as d:
            root = Path(d)
            run(root, 2, 1, False, False)
            first = root / "0001.json"
            original = read(first, 0)
            with (
                patch("campaign.batch", side_effect=KeyboardInterrupt),
                self.assertRaises(KeyboardInterrupt),
            ):
                run(root, 2, 1, False, False)
            run(root, 2, 1, False, False)
            self.assertEqual(original, read(first, 0))
            first.write_bytes(original[:-1])
            with self.assertRaises(ValueError):
                run(root, 2, 1, False, False)
            with self.assertRaises(ValueError):
                save(first, b"x" * (CAP + 1))

    def test_retry(self) -> None:
        with TemporaryDirectory() as d:
            root = Path(d)
            with patch("campaign.batch", side_effect=ValueError), self.assertRaises(ValueError):
                run(root, 1, 1, False, False)
            run(root, 1, 1, False, True)
            run(root, 1, 1, True, True)
