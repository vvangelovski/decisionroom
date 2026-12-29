# Author and release a policy

Run these examples in order in one interpreter. Each subsequent chapter starts fresh. The example policies are synthetic.
## Try it

Run `python -m decisionroom.studio` and open http://127.0.0.1:8813/ on the same computer. Select Maintenance, choose a pump, clear urgency, set the inspection date to 2026-01-01 and enter 750.00. Run the simulation. Edit Threshold and change 750.00 to 750.01. The same job moves from quality to manager. Fourteen of 162 example decisions change. With Procurement, raising the threshold from 2000.00 to 2000.01 changes 16 of 162.

Use Edit JSON to paste a previous export, change the schema or edit multiple rules together. Supply integer scores before selecting numeric aggregations. Export preserves the draft, including invalid coverage, so call publish before using it. Switching domains or reloading discards unsaved edits. Version numbers on JSON imports are your responsibility. The interface is for one local developer using trusted sample data. It has no shared database, authentication or approval process.

## Build a policy

This tutorial is executable with `python -S tutorial.py` in the source tree.

```python
from datetime import date
from decimal import Decimal
from decisionroom import Matrix

spec = {
    "domain": "orders",
    "version": 1,
    "mode": "first",
    "fields": {
        "amount": {"type": "decimal", "scale": 2, "min": "0.00", "max": "99999.99"},
        "due": {"type": "date", "min": "2025-01-01", "max": "2030-12-31"},
        "vendor": {"type": "category", "choices": ["new", "approved"]},
    },
    "rules": [
        {
            "name": "New supplier",
            "when": [["vendor", "==", "new"], ["amount", ">=", "2000.00"]],
            "then": "director",
        },
        {"name": "Late", "when": [["due", "<", "2026-01-01"]], "then": "buyer"},
        {"name": "Ordinary", "when": [], "then": "manager"},
    ],
}
orders = Matrix(spec).publish()
facts = {"amount": Decimal("2000.00"), "due": date(2026, 1, 1), "vendor": "new"}
assert orders.evaluate(facts) == "director"
result = orders.decide(facts)
assert result.matches == ("New supplier", "Ordinary")
assert result.selected == ("New supplier",)
assert orders.replay(result.evidence) == result
print(result.explain())
```

## Preview a change

```python
draft = orders.document
draft["version"] += 1
draft["rules"][0]["when"][1][2] = "2000.01"
next_orders = Matrix(draft).publish()
batch = [facts, {**facts, "vendor": "approved"}]
assert orders.impact(next_orders, batch) == [
    {"index": 0, "before": "director", "after": "manager"}
]
compare = orders.comparator(next_orders)
assert compare(facts) == ("director", "manager")
assert not next_orders.check()["issues"]
```

## Collect and aggregate

```python
draft = orders.document
draft["mode"] = "sum"
for row, points in zip(draft["rules"], [8, 2, 0], strict=True):
    row["then"] = points
score = Matrix(draft).publish()
assert score.evaluate({**facts, "due": "2025-12-31"}) == 10
draft["mode"] = "collect"
assert Matrix(draft).publish().evaluate(facts) == (8, 0)
```

## Contract and limits

- Use a JSON-compatible policy document. Facts may be a dictionary or a dataclass instance with exactly the declared fields. The field types are boolean, integer, decimal, date and category. Integers, dates and decimals have inclusive bounds. Decimal values use strings or Decimal with up to the declared scale, from zero to nine places, and at most 18 integer digits. Use a calendar date or YYYY-MM-DD. Categories use distinct strings.
- Rules are ordered. Each condition compares one field to a literal using ==, !=, <, <=, >, >= or in. Boolean and categorical fields support equality, inequality and membership. All tests in a row must match. An empty list always matches.
- Unique requires one hit. First picks the earliest match. Collect returns a tuple in row order. Count counts every matching row, including a fallback. Sum, min and max require integer outputs. Use minor units when aggregating money. Other outputs may be strings or integers. No hit is an error for every strategy.
- Check partitions each field at literal boundaries, then merges prefixes with the same remaining rule mask. It returns one witness per issue type and lists unreachable rows. Publish rejects gaps and unique overlaps. It validates in memory and writes nothing. The indexed evaluator intersects per-field rule masks. The explanation path independently evaluates conditions and includes all hits.
- Up to 64 fields and 256 rows are accepted. Exact checking defaults to 50,000 symbolic states, with further work limits of five million units for coverage and 500,000 per field index. Exceeding a budget raises an error. Split complex policies. Comparisons require equal schemas. Impact reports output changes using zero-based indexes.
- Receipts include the entire policy and input facts. Protect them as sensitive data. Replay checks internal consistency against a trusted Matrix. It does not authenticate who produced a receipt. The original two-field Policy and Case API remains available with its original receipt format.

## Declare typed rules

The builder uses generic column references. Editors can offer field-specific methods and a type checker can reject a string threshold for a Decimal column. Pass multiple conditions as separate arguments. Use is_ for equality. All policy constructors are in decisionroom.dsl.

```python
from decisionroom.dsl import Rules, boolean, money

urgent = boolean("urgent")
cost = money("cost", Decimal("0"), Decimal("99999"))
maintenance = (
    Rules("maintenance", 1, urgent, cost)
    .when("Safety", urgent.is_(True), then="safety")
    .when("Review", cost >= Decimal("750.00"), then="quality")
    .when("Default", then="manager")
    .build()
)
report = maintenance.check()
assert not report["issues"]
assert not report["unreachable"]
```

## Test transitions and find the nearest outcome

For each field the generator probes limits, cut points and their neighbors while holding other fields fixed. It adds witnesses for reachable terminal masks. Check outcomes against your own expected values. A counterfactual minimizes the number of altered fields, then summed integer steps. One step means one integer, day, smallest decimal increment or category switch. This ordering is a mathematical convention. It cannot determine whether an action is appropriate. Lock facts that cannot change. A missing solution returns None.

```python
job = {"urgent": False, "cost": "750.00"}
answer = maintenance.nearest(job, "manager", locked=["urgent"])
assert answer["changed"] == {"cost": ["750.00", "749.99"]}
assert maintenance.replay(answer["receipt"]).value == "manager"
assert maintenance.nearest(job, "safety", locked=["urgent"]) is None
checks = [
    (x, "safety" if x["urgent"] else "quality" if Decimal(x["cost"]) >= 750 else "manager")
    for x in maintenance.boundaries(job)
]
assert maintenance.verify_cases(checks) == []
```

## Batch decisions and repeated simulations

Batch consumes an iterable lazily. Prepare materializes a snapshot. Index fields whose thresholds change frequently. The first preview builds any missing indexes on demand. The candidate must have the same schema. Output changes, reordering or a different matching strategy can force a complete scan. Rebuild the snapshot when source records change.

```python
jobs = [job, {"urgent": True, "cost": "750.00"}, {"urgent": False, "cost": "800.00"}]
assert list(maintenance.batch(jobs)) == ["quality", "safety", "quality"]
snapshot = maintenance.prepare(jobs).index("cost")
new_spec = maintenance.document
new_spec["version"] = 2
new_spec["rules"][1]["when"][0][2] = "760.00"
revision = Matrix(new_spec).publish()
preview = snapshot.preview(revision)
assert preview["changes"] == [{"index": 0, "before": "quality", "after": "manager"}]
assert preview["changes"] == snapshot.preview(revision, incremental=False)["changes"]
```

## Review, activate and roll back

The registry is an optional local SQLite event log. Its triggers reject updates and deletes. Policies receive strictly increasing versions. The application supplies authenticated identities and trusted role lists. These are local checks, and database administrators can change the database directly. Use one connection per thread. Activation checks the expected active version inside a write transaction. A rollback appends an event, preserving both versions and their original approvals.

```python
from decisionroom.registry import Registry

registry = Registry(":memory:", reviewers={"sam", "leo"}, operators={"mia"}, quorum=2)
try:
    for number, table, expected in [(1, maintenance, None), (2, revision, 1)]:
        registry.submit(table, "ada", "Update repair threshold")
        for reviewer in ["sam", "leo"]:
            registry.approve("maintenance", number, reviewer, "Checked boundary cases")
        registry.activate("maintenance", number, "mia", "Release", expected=expected)
    assert registry.get("maintenance").evaluate(job) == "manager"
    registry.activate("maintenance", 1, "mia", "Revert pilot", expected=2, rollback=True)
    assert registry.get("maintenance").evaluate(job) == "quality"
    assert registry.history("maintenance")[-1]["action"] == "rollback"
finally:
    registry.close()
```

## Studio grid

Use Edit grid to change rule names, conditions, results and priority. An empty cell matches every value. Enter a literal, a comparison such as >= 750.00, a membership list such as in ["press","pump"], or several tests separated by spaces around &&. Quote text that resembles a number. Shift-click a range, copy it or fill down with Ctrl+D. Paste tab-separated values from a spreadsheet, undo or redo, then select Check and apply. The editor refuses changes with coverage errors. To explore alternatives, open Find the smallest change and enter an outcome and optional comma-separated locked fields. For full precision in the browser keep large integers within JavaScript's safe range.
