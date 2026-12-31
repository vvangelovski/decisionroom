"""Run only the deterministic research checks in this directory."""

from unittest import TestResult, TestSuite, defaultTestLoader

from .test_destinations import Destinations
from .test_minimum import Minimum


def main() -> None:
    suite = TestSuite(
        defaultTestLoader.loadTestsFromTestCase(cls) for cls in (Minimum, Destinations)
    )
    result = TestResult()
    suite.run(result)
    for case, detail in result.failures + result.errors:
        print(case, detail)
    if not result.wasSuccessful() or result.testsRun != 6 or result.skipped:
        raise SystemExit(1)
    print("verified", result.testsRun)


if __name__ == "__main__":
    main()
