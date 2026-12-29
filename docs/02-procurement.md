# Procurement walkthrough

A buyer knows the order amount but has not yet classified the supplier. The buyer should only be asked for information that can affect routing. Run the blocks below in one Python session.

## Infer columns from an order

Use a frozen dataclass when your application already has a typed request. Bounds define the domain that the analyzer will check. A string Literal gives the engine a finite supplier list.

```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Literal
from decisionroom import MISSING, Matrix
from decisionroom.dsl import Bounds, Rules


@dataclass(frozen=True)
class Purchase:
    amount: Annotated[Decimal, Bounds(Decimal("0"), Decimal("9999.99"))]
    supplier: Literal["new", "approved"]
    urgent: bool = False


builder = Rules.for_model(Purchase, domain="procurement", version=1)
amount, supplier, urgent = (builder.columns[k] for k in ("amount", "supplier", "urgent"))
policy = (
    builder.when("Urgent", urgent.is_(True), then="director")
    .when("New vendor", supplier.is_("new"), amount >= Decimal("2000"), then="director")
    .when("Threshold", amount >= Decimal("2000"), then="finance")
    .when("Routine", then="manager")
    .build()
)
order = Purchase(Decimal("2000"), "approved")
assert policy.evaluate(order) == "finance"
```

## Ask one useful question

A missing field and the MISSING singleton mean the same thing for partial evaluation. A default on a dataclass only applies when you construct the dataclass. Partial evaluation does not assume defaults.

```python
pending = policy.partial({"amount": "2000.00", "urgent": False, "supplier": MISSING})
assert pending.possible_outcomes == {"director", "finance"}
assert pending.value is MISSING
assert pending.next_question == "supplier"
assert policy.partial({"amount": "100.00", "urgent": False}).value == "manager"
```

The second call reaches a decision for either supplier class. Required facts are fields that can still affect an outcome under some completion. Ask again after each answer. The engine chooses the first influential field in canonical name order, without assuming a probability distribution.

## Explain the result and compare alternatives

Hold supplier and urgency fixed. The permitted direction is non-increasing. A unit of amount means one cent, so the cost below is two points per cent. Review suggestions against business constraints before acting on them.

```python
answer = policy.decide(order)
assert answer.matches == ("Threshold", "Routine")
assert answer.selected == ("Threshold",)
choices = policy.alternatives(
    order,
    "manager",
    locked=["supplier", "urgent"],
    costs={"amount": 2},
    directions={"amount": "decrease"},
    count=3,
)
assert [c["cost"] for c in choices] == [2, 4, 6]
assert choices[0]["facts"]["amount"] == "1999.99"
assert all(policy.replay(c["receipt"]).value == "manager" for c in choices)
```

## Audit a version without historical records

Change the finance threshold alone. A new supplier still goes to the director at the old threshold. For approved suppliers the only affected records are non-urgent orders between 2000.00 and 2099.99, inclusive.

```python
draft = policy.document
draft["version"] += 1
draft["rules"][2]["when"][0][2] = "2100.00"
proposal = Matrix(draft).publish()
impact = policy.diff(proposal)
assert impact.total == 4_000_000
assert impact.changed == 10_000
assert not impact.new_conflicts
for witness in impact.counterexamples:
    assert policy.evaluate(witness) != proposal.evaluate(witness)
```

These are counts of distinct valid inputs. To estimate actual exposure, pass representative rows to impact or prepare a snapshot. A version bump alone leaves the routing function equivalent.

## Strengthen the test suite

Start with independent business expectations. Generated fixtures capture current behavior, which can include existing mistakes. Mutation testing checks sensitivity to deleted rules and altered comparisons.

```python
assert not proposal.verify_cases(
    [(order, "manager"), (Purchase(Decimal("2100"), "approved"), "finance")]
)
suite = proposal.generate_tests()
assert not suite.coverage()["uncovered"]
suite.strengthen()
assert not suite.mutations()["survived"]
source = suite.export_pytest()
assert "test_policy" in source
```

Save the returned Python source as test_policy.py and run it with pytest if desired. It embeds the candidate document. To gate a replacement policy, run verify_cases with the saved fixtures against that candidate and review intentional differences. A mutation score covers only this generator's operators.
