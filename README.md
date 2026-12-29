<img src="decisionroom/icon.svg" width="80" height="80" alt="Decisionroom logo">

# Decisionroom

A standalone Python decision engine for typed rules, policy simulation and replayable explanations.

Give it a purchase order or maintenance report. Find out who should review it, which rule applied and whether a proposed policy would change the answer. Decisions run in memory. The optional local registry uses SQLite. The package has zero required third-party dependencies.

[Verification](https://github.com/vvangelovski/decisionroom/actions/workflows/verification.yml) · [Benchmark report](https://github.com/vvangelovski/decisionroom/blob/main/REPORT.md) · [Contributing](https://github.com/vvangelovski/decisionroom/blob/main/CONTRIBUTING.md) · [MIT license](https://github.com/vvangelovski/decisionroom/blob/main/LICENSE)

## Install locally

From a clone, run `python -m pip install .` in a virtual environment. To try the standalone engine without installing anything, run `python -S verify.py` at the repository root.

Use Python 3.12 or later. This developer preview was tested on CPython 3.12, 3.13, 3.14 and 3.15, including the free-threaded 3.15 build. From the directory containing the wheel, run the following command.

```sh
python -m pip install --no-index --no-deps decisionroom-0.5.0.dev40-py3-none-any.whl
```

You can also run the examples directly from the extracted source folder. Open the bundled handbook offline for searchable guides, examples and the API reference.

## Your first decision

A repair costing exactly 750.00 requires quality review. Urgent work always goes to safety first.

```python
from decimal import Decimal
from decisionroom.dsl import Rules, boolean, money

urgent = boolean("urgent")
cost = money("cost", Decimal("0"), Decimal("5000"))
repairs = (
    Rules("repairs", 1, urgent, cost)
    .when("Immediate", urgent.is_(True), then="safety")
    .when("Threshold", cost >= Decimal("750.00"), then="quality")
    .when("Routine", then="manager")
    .build()
)
job = {"urgent": False, "cost": "750.00"}
assert repairs.evaluate(job) == "quality"
decision = repairs.decide(job)
assert decision.selected == ("Threshold",)
assert repairs.replay(decision.evidence) == decision
assert repairs.partial({"urgent": True}).value == "safety"
```

## Try a change before publishing

Raise the threshold by one cent. Only one possible input changes, the non-urgent job costing exactly 750.00. A one-cent change is enough to test an inclusive boundary.

```python
from decisionroom import Matrix

draft = repairs.document
draft["version"] = 2
draft["rules"][1]["when"][0][2] = "750.01"
candidate = Matrix(draft).publish()
comparison = repairs.diff(candidate)
assert comparison.changed == 1
assert comparison.counterexamples == (job,)
assert candidate.evaluate(job) == "manager"
```

## Choose a guide

- [Author and release a policy](docs/01-foundations.md) covers JSON, the Python builder, aggregation, Studio and approval history.
- [Procurement walkthrough](docs/02-procurement.md) follows an incomplete request through routing, policy changes and regression testing.
- [Composition and interchange](docs/03-interop.md) covers shared clauses, pipelines, DMN and legacy migration.
- [API reference](docs/04-reference.md) lists types, return values, limits and failure modes.
- [Performance and troubleshooting](docs/05-operations.md) covers workers, benchmarks, deployment boundaries and recovery.

Run `python -m decisionroom.studio` and visit http://127.0.0.1:8813/ to edit a synthetic policy. Use the source distribution for `python -S tutorial.py` and `python -S -m unittest discover`. Keep assertions enabled. The complete lab adds benchmark scripts and raw measurements.

## Review a change from the command line

Run these commands in an empty working directory. The first creates the policy. The second checks whether every valid input receives a decision. The third writes runnable regression cases.

```sh
python -m decisionroom init maintenance > policy.json
python -m decisionroom check policy.json
python -m decisionroom export-tests policy.json > test_repair.py
```

- [Explain a disputed decision](docs/06-explain.md) finds sufficient evidence, asks a cheaper question and diagnoses conflicts.
- [Write a policy in Python](docs/07-python.md) compares class declarations, expressions and incremental sessions.
- [Deploy a correction](docs/08-release.md) rehearses approvals, shadow evaluation, a canary, time travel and rollback.
- [Migrate and automate](docs/09-migration.md) covers extended DMN, CLI contracts and upgrade checks.
- [Signature index](docs/10-signatures.md) lists the supported entry points by module.

For a first pilot, take one historical review queue and run a candidate alongside the current policy. Investigate every disagreement before assigning work from the new result.
