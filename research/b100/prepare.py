"""Untimed, tiny offline rehearsal. No worker dispatch."""

import json
from collections import Counter
from contextlib import redirect_stdout
from difflib import unified_diff
from hashlib import sha256
from io import StringIO
from pathlib import Path
from unittest import TestResult, defaultTestLoader

from decisionroom import Matrix
from research.dvp.mutants import census, strengthen
from research.policy.test_minimum import trap

from .campaign import guard, manifest, schedule
from .cases import document, scenarios


def authoring() -> dict[str, object]:
    def lines(name: str) -> int:
        return sum(
            bool(x.strip()) and not x.strip().startswith("#")
            for x in Path(__file__).with_name(name + ".py").read_text().splitlines()
        )

    old = document("maintenance")
    new = document("maintenance")
    new["rules"][2]["when"][0][1] = ">"

    def text(doc: object) -> list[str]:
        return json.dumps(doc, sort_keys=True, indent=2).splitlines()

    diff = list(unified_diff(text(old), text(new), lineterm=""))
    example = {"flagged": 0, "quantity": 1, "kind": 1, "days": 0, "cents": 75000}
    assert (
        Matrix(old).evaluate(example) == "quality"
        and Matrix(new).evaluate(example) == "manager"
    )
    new["rules"][2]["when"][0][1] = "bogus"
    try:
        Matrix(new)
    except ValueError as exc:
        diagnostic = str(exc)
    else:
        raise AssertionError("invalid operator accepted")
    return {
        "rule_json_lines": len(text(old["rules"])),
        "adapter_lines": lines("adapters"),
        "test_lines": lines("test_contract") + lines("test_plan"),
        "change": diff,
        "diagnostic": diagnostic,
    }


def main() -> None:
    guard()
    names = [
        "research.b100.test_contract",
        "research.b100.test_plan",
        "research.dvp.test_choices",
        "research.dvp.test_tables",
        "research.dvp.test_generation",
        "research.policy.test_destinations",
        "test_m40.Features.test_links",
        "test_m40.Features.test_dmn",
    ]
    suite = defaultTestLoader.loadTestsFromNames(names)
    result = TestResult()
    transcript = StringIO()
    with redirect_stdout(transcript):
        suite.run(result)
    if result.errors or result.failures or result.skipped or result.testsRun != 27:
        raise SystemExit(str((result.errors, result.failures, result.skipped)))
    mutations = []
    for tests in (((0,),), strengthen(trap, ((0,),))):
        counts = Counter(x.status for x in census(trap, tests).values())
        mutations.append(
            {
                "counts": counts,
                "score": counts["killed"] / (counts["killed"] + counts["surviving"]),
            }
        )
    report = manifest()
    report.update(
        tests=result.testsRun,
        oracle=transcript.getvalue(),
        mutations=mutations,
        authoring=authoring(),
        scenarios=scenarios(),
        plans={
            g: schedule(g, "maintenance")
            for g in ("wire", "normalized", "scale", "phases", "threads")
        },
        trials="unrun",
    )
    raw = json.dumps(report, sort_keys=True)
    print(
        json.dumps(
            {"sha256": sha256(raw.encode()).hexdigest(), "report": report}, sort_keys=True
        )
    )


if __name__ == "__main__":
    main()
