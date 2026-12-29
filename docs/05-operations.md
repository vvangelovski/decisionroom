# Performance and troubleshooting

## Choose an execution path

A developer evaluating one order can start with evaluate. A service explaining a past outcome needs decide and a protected copy of its evidence. For repeated evaluation of the same schema, compile once and reuse the plan. The compiler generates instructions from numeric positions. User names and literals remain data. Plans keep a bounded cache of dates. They do not cache completed decisions.

```python
from decisionroom import Matrix
from decisionroom.examples import cases, example

orders = Matrix(example("procurement")).publish()
rows = list(cases("procurement"))
plan = orders.compiled()
expected = list(orders.batch(rows))
assert list(plan.batch(rows)) == expected
assert list(plan.batch(rows, workers=2, backend="threads", chunk_size=32)) == expected
```

Auto uses processes with the GIL enabled and threads when disabled. Serial execution avoids worker startup. Put process-based callers in a Python file behind the standard main guard. Rows must be pickleable. The script below prints 162 when run directly. It also works in a clean source extraction.

```python
from decisionroom import Matrix
from decisionroom.examples import cases, example


def run_orders():
    table = Matrix(example("procurement")).publish()
    results = list(table.compiled().batch(cases("procurement"), workers=2, chunk_size=40))
    assert results == list(table.batch(cases("procurement")))
    print(len(results))


if __name__ == "__main__":
    run_orders()
```

If an input iterator performs database queries, keep the connection in the parent and pass plain dictionaries to workers. A worker failure can arrive after earlier outputs have been consumed. Make downstream writes transactional or idempotent.

## Debug a coverage error

A strict table with an inclusive threshold and its inclusive inverse overlaps at the boundary. Check the concrete witness before editing the rule.

```python
from decisionroom import Matrix
from decisionroom.dsl import Rules, integer

days = integer("days", 0, 30)
valid = (
    Rules("due", 1, days, mode="unique")
    .when("Fresh", days < 7, then="wait")
    .when("Late", days >= 7, then="escalate")
    .build()
)
bad = valid.document
bad["rules"][0]["when"][0][1] = "<="
draft = Matrix(bad)
assert draft.check()["issues"][0]["facts"] == {"days": 7}
assert valid.diff(draft).changed == 1
assert valid.diff(draft).new_conflicts
try:
    draft.publish()
except ValueError as error:
    assert "overlap" in str(error)
else:
    raise AssertionError("The overlapping table was accepted")
```

## Diagnose unexpected results

| Symptom | First check | Action |
|---|---|---|
| No match | Inspect check().issues | Supply a missing interval or intentional fallback |
| Multiple matches | Read the overlap witness and rule names | Decide which rule owns the boundary |
| A rule never fires | Inspect unreachable | Check earlier rows and impossible conjunctions |
| An integer is rejected | Check whether a bool or decimal string was submitted | Parse inputs before evaluation |
| Decimal precision error | Inspect trailing fractional digits | Choose the business rounding convention outside the engine |
| Unexpected question | Check which keys were omitted | Declare known constraints. Missing values span the legal domain |
| No counterfactual | Inspect the target type, locked fields and permitted directions | Verify feasibility without changing protected facts |
| Budget exceeded | Check rule count, field partitions and hit strategy | Split the table. Record the result as inconclusive |
| Stale activation | Read current and history | Reload the approved candidate and review intervening events |
| Replay mismatch | Load the exact policy version | Preserve the original evidence. Check data conversion and version selection |
| Studio loses a draft | Browser tab was refreshed or examples switched | Use Export draft before leaving the page |
| Parallel execution fails | Check the main guard and worker serialization | Start with serial evaluation and isolate the failing record |

## Verification and release discipline

Run the unit suite, tutorial runner and both domain fixtures before changing a published policy. Check diff against the prior release and review at least one witness from each changed group. Evaluate impact on authorized sample records separately. Store the approved document, version and review history. A receipt contains the full inputs and rule document. Restrict access and avoid logging raw receipts. Replay can verify consistency with a pinned policy but cannot establish the identity of its author.

Python 3.15 uses native sentinel and frozendict when present. Earlier supported interpreters use an enum singleton and a read-only mapping proxy. Compare MISSING by identity and use mapping methods on traces. Use JSON-compatible facts rather than serializing missing markers. The core requires no third-party runtime packages. Development, benchmarks and rebuilding the offline guide use separate tools.
