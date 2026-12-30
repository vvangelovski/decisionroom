"""Research runner. Suspicions are recorded separately from passing assertions."""

from unittest import TestCase

from .adapter import Registry, matrix
from .test_policy import PolicyStudy
from .toolkit import Row


def probes() -> None:
    check = TestCase()
    m = matrix((Row("only", (), 1),), (1,))
    f = {"x": 0}
    check.assertIs(type(m.evaluate(f)), int)
    check.assertEqual(m.verify_cases([(f, 1)]), [])
    check.assertEqual(len(m.verify_cases([(f, 2)])), 1)
    check.assertIsNotNone(m.nearest(f, 1))
    check.assertIsNone(m.nearest(f, 2))
    check.assertEqual(m.alternatives(f, 2), [])
    check.assertEqual(m.alternatives(f, 1)[0]["facts"], f)
    db = Registry(":memory:", reviewers=["r"], operators=["o"])
    try:
        release = db.propose(m)
        check.assertTrue(release.verify([(f, 1)])["ok"])
        with check.assertRaisesRegex(ValueError, "expectations"):
            release.verify([(f, 2)])
        print("Type probe. Expected integer 1 only. Boolean True observed:")
        print("verify_cases failures", m.verify_cases([(f, True)]))
        try:
            print("Release accepts", release.verify([(f, True)])["ok"])
        except ValueError as exc:
            print("Release rejects", str(exc))
        print("nearest finds destination", m.nearest(f, True) is not None)
        print("alternatives count", len(m.alternatives(f, True)))
    finally:
        db.close()
    zero = matrix((Row("only", (), 0),), (1,))
    check.assertEqual(len(zero.verify_cases([(f, 1)])), 1)
    print("Integer 0 versus False failures", zero.verify_cases([(f, False)]))
    receipt = m.decide(f).evidence
    check.assertEqual(m.replay(receipt).value, 1)
    with check.assertRaises(ValueError):
        m.replay(receipt | {"value": True})
    del receipt["facts"]
    try:
        m.replay(receipt)
    except (ValueError, KeyError) as exc:
        print("Missing facts. Expected ValueError. Observed", type(exc).__name__, str(exc))
    else:
        raise AssertionError("incomplete receipt accepted")


def main() -> None:
    names = sorted(n for n in dir(PolicyStudy) if n.startswith("test_"))
    TestCase().assertEqual(len(names), 6)
    for name in names:
        PolicyStudy(name).debug()
    print("Six finite studies complete. Separate open probes follow.")
    probes()


if __name__ == "__main__":
    main()
