"""Serial runner with no timing output."""

import unittest

from .test_study import Study


def main() -> None:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Study)
    result = unittest.TestResult()
    suite.run(result)
    for case, detail in result.errors + result.failures:
        print(case, detail)
    if not result.wasSuccessful() or result.skipped or result.testsRun != 8:
        raise SystemExit(1)
    print("verified", result.testsRun)


if __name__ == "__main__":
    main()
