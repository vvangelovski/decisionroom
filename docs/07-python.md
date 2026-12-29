# Write a policy in Python

## Choose the smallest API that fits

| Need | Start with | What you can verify |
|---|---|---|
| Reusable, named rows in code | DecisionTable | The same coverage and diff checks as Matrix |
| Dynamic columns or documents | Rules or Matrix | Finite-domain proofs, generated tests and replay |
| Relationships between two inputs | Expressions | Concrete tests and a trace of derived values |
| Frequently edited form | Matrix.session | Recompute changed fields and compare against a fresh decision |

## Declare rows in priority order

```python
from decisionroom import DecisionTable, rule, otherwise
from decisionroom.dsl import boolean, integer


class Purchase(DecisionTable):
    high = boolean("high")
    bids = integer("bids", 0, 100)
    escalation = rule(high.is_(True), then="director")
    tender = rule(bids < 2, then="review")
    routine = otherwise("manager")


orders = Purchase.build(domain="procurement", version=1).publish()
assert orders.evaluate({"high": False, "bids": 1}) == "review"
```

Attributes name the rows. Column names are the keys in facts. The default mode is first. Overriding a base attribute retains its original position. Inspect the built document before changing inherited precedence. Use is_ for equality and separate tests for conjunction.

## Change a form without rebuilding the policy

```python
session = orders.session({"high": False, "bids": 1})
assert session.update(bids=2) == "manager"
assert session.recomputed == ("bids",)
assert session.patch({"bids": 2}) == "manager"
assert not session.recomputed
try:
    session.update(high=True, bids=-1)
except ValueError:
    assert session.evaluate() == "manager"
else:
    raise AssertionError("Invalid patch accepted")
```

A session owns one complete record. It validates the patch before replacing any values and updates a tree of row masks. Give each form its own session. Use partial for an incomplete form and a compiled plan for independent rows.

## Compare the quote with its own budget

```python
from decimal import Decimal
from decisionroom.expressions import Expressions, ref, call

price = ref("quote.unit")
total = price * ref("quote.qty") + ref("shipping").coalesce(Decimal("0"))
quotes = Expressions(derived={"total": total}, functions={"length": len})
quotes.when("over", ref("total") > ref("budget"), then="finance")
quotes.when("thin", call("length", ref("offers")) < 2, then="review")
quotes.when("ok", then="manager")
facts = {
    "quote": {"qty": 3, "unit": Decimal("10.05")},
    "shipping": None,
    "budget": Decimal("30.14"),
    "offers": ["a", "b"],
}
answer = quotes.decide(facts)
assert answer.rule == "over" and answer.derived["total"] == Decimal("30.15")
assert quotes.evaluate(facts | {"budget": Decimal("30.15")}) == "manager"
```

Use trusted mappings or dataclasses. Null is explicit. Missing mapping keys raise KeyError. Derived expressions run in insertion order, with shared expression objects memoized per decision. Register pure functions only. The engine rejects scalar floats and traps inexact decimal results at 60 digits. A registered function remains Python code with access to the process. Validate the types of nested data at the boundary.

## Combine calendar arithmetic with a collection

```python
from datetime import date, timedelta

visits = Expressions()
visits.when(
    "due",
    ref("last") + timedelta(days=30) <= ref("today"),
    ref("tags").contains("critical"),
    then="inspect",
)
visits.when("later", then="wait")
assert (
    visits.evaluate(
        {"last": date(2026, 1, 1), "today": date(2026, 1, 31), "tags": ["critical"]}
    )
    == "inspect"
)
assert "symbolic" not in visits.capabilities
```

For a provable downstream table, compute a small trusted classification first and pass it to a bounded Matrix. Proofs then apply to that classification boundary. Test the preprocessing independently, including rounding, missing values and dates.
