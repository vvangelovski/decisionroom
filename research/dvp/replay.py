"""Run focused tests and emit deterministic research evidence."""

from hashlib import sha256
from unittest import TestResult, defaultTestLoader

from research.policy.exact import apply
from research.policy.test_minimum import trap

from .fixtures import generate
from .mutants import census, query_census
from .tables import compare, optimize
from .test_choices import base, examples


def main() -> None:
    suite = defaultTestLoader.loadTestsFromNames(
        ["research.dvp.test_" + name for name in ("tables", "choices", "generation")]
    )
    result = TestResult()
    suite.run(result)
    if not result.wasSuccessful() or result.skipped or result.testsRun < 11:
        raise SystemExit(str((result.errors, result.failures, result.skipped, result.testsRun)))
    print(result.testsRun, "passed")
    for mode in (False, True):
        s = optimize(trap, audit=mode)
        print("audit", mode, s)
        print(compare(trap, apply(trap, s.winners[0]), audit=True).explanations())
    for name in ("maintenance", "procurement"):
        cases = generate(name)
        print(name, len(cases), sha256(repr(cases).encode()).hexdigest())
    print(census(trap, ((0,),)))
    print(query_census(base, ((0, 0, 0, 0),)))
    print(examples(), end="")


if __name__ == "__main__":
    main()
