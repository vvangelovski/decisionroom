from unittest import TestCase

from decisionroom import Matrix
from decisionroom.registry import Registry


def policy(mode: str = "first") -> Matrix:
    return Matrix(
        {
            "domain": "routing",
            "version": 1,
            "mode": mode,
            "fields": {"x": {"type": "boolean"}},
            "rules": [
                {"name": "yes", "when": [["x", "==", True]], "then": 1},
                {"name": "default", "when": [], "then": 0},
            ],
        }
    )


class Results(TestCase):
    def setUp(self) -> None:
        self.db = Registry(":memory:", reviewers=["r"], operators=["o"])
        self.addCleanup(self.db.close)
        self.facts = {"x": True}

    def test_submit(self) -> None:
        release = self.db.propose(policy())
        for wrong in (True, 1.0, "1", 2):
            with self.assertRaisesRegex(ValueError, "Business expectations"):
                release.submit("a", "wrong", [(self.facts, wrong)])
            self.assertEqual(self.db.history("routing"), [])
        release.submit("a", "right", [(self.facts, 1)])

    def test_result_types(self) -> None:
        for mode, correct, aliases in (
            ("first", 1, (True, 1.0)),
            ("sum", 1, (True, 1.0)),
            ("collect", (1, 0), ((True, 0), (1, False), (1.0, 0))),
        ):
            m = policy(mode)
            self.assertEqual(m.verify_cases([(self.facts, correct)]), [])
            self.assertIsNotNone(m.nearest(self.facts, correct))
            self.assertTrue(m.alternatives(self.facts, correct))
            for wrong in aliases:
                with self.subTest(mode=mode, wrong=wrong):
                    self.assertEqual(len(m.verify_cases([(self.facts, wrong)])), 1)
                    self.assertIsNone(m.nearest(self.facts, wrong))
                    self.assertEqual(m.alternatives(self.facts, wrong), [])

    def test_targets(self) -> None:
        m = policy()
        out = m.decide(self.facts)
        self.assertTrue(out.why_not(0))
        self.assertEqual(out.why_not(False), [])
        self.assertIsNone(m.nearest(self.facts, False))
        self.assertEqual(out.how_to(False), [])

    def test_replay(self) -> None:
        m = policy()
        original = m.decide(self.facts)
        receipt = original.evidence
        self.assertEqual(m.replay(receipt), original)
        for key in ("facts", "value", "policy"):
            with self.assertRaises(ValueError):
                m.replay({k: v for k, v in receipt.items() if k != key})
        for change in ({"value": True}, {"facts": None}, {"value": object()}):
            with self.assertRaises(ValueError):
                m.replay(receipt | change)

    def test_retained(self) -> None:
        release = self.db.propose(policy())
        case = [self.facts, 1]
        release.submit("a", "pin", [case])
        self.db.approve("routing", 1, "r", "ok")
        self.facts["x"] = False
        with self.assertRaises(ValueError):
            release.verify([case])
        release.activate("o", "go")
        self.assertEqual(self.db.current("routing"), 1)
