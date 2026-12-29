# Composition and interchange

## Share a fragment

A library is a Rules builder that may be incomplete. Include copies its rows into a receiving builder at the point of insertion. Use a prefix to avoid duplicate names. The receiving policy supplies the fallback and hit strategy.

```python
from decisionroom import Pipeline
from decisionroom.dsl import Rules, boolean, category, integer

urgent = boolean("urgent")
common = Rules("shared", 1, urgent).when("priority", urgent.is_(True), then="high")
repairs = integer("repairs", 0, 100)
risk = (
    Rules("inspection", 1, urgent, repairs)
    .include(common, prefix="common.")
    .when("Repeated", repairs >= 2, then="high")
    .when("Ordinary", then="low")
    .build()
)
assert risk.decide({"urgent": True, "repairs": 0}).selected == ("common.priority",)
```

## Connect two decisions

The keyword name of a step is the input name for later steps. A pipeline only accepts its external inputs. It rejects a caller supplying a computed risk value. Keep side effects such as assigning a ticket outside the decision.

```python
level = category("risk", "high", "low")
routing = (
    Rules("routing", 1, level)
    .when("Escalate", level.is_("high"), then="safety")
    .when("Routine", then="manager")
    .build()
)
desk = Pipeline(risk=risk, review=routing)
trace = desk.decide({"urgent": False, "repairs": 2})
assert trace["risk"].value == "high"
assert trace["review"].value == "safety"
assert routing.replay(trace["review"].evidence).value == "safety"
```

## Exchange a bounded decision table in default mode

Export a single DMN 1.3 table and explicitly supply the bounds when reading it back. The engine compares outcomes across the entire declared domain. Imported row IDs become rule names. Retain the original JSON for replay of historical receipts.

```python
from decisionroom.dmn import export_dmn, load_dmn

xml = export_dmn(risk)
restored = load_dmn(xml, fields=risk.document["fields"], domain="inspection", version=2)
assert risk.diff(restored).equivalent
assert restored.evaluate({"urgent": False, "repairs": 2}) == "high"
```

| DMN feature | Supported scope |
|---|---|
| Shape | One definitions element, one decision, one table, one scalar output |
| Hit policies | FIRST and UNIQUE |
| Inputs | Named fields with explicit type references and caller-supplied bounds |
| Tests | Wildcard, equality and one ordered literal comparison per cell |
| Results | Uniform string or integer values. The exported output is named route |
| Outside the default subset | General FEEL, formulas, ranges, multiple conditions per cell, membership, inequality by !=, aggregation, linked decisions and extensions |

The importer accepts plain XML text up to 262,144 characters. It rejects declaration constructs beginning with <! including comments. Exchange trusted generated documents. External engine verification used normalized integer inputs and string outcomes. Internal round trips also exercise dates, categories, booleans and fixed decimals. Different DMN engines can interpret these types differently.

## Migrate an existing two-field policy

The original Policy API uses an exclusive stop. Matrix uses inclusive bounds. Keep the legacy policy available to replay format 1 evidence. Store format 2 evidence with the new policy. This example exhausts the old finite domain before switching.

```python
from dataclasses import dataclass
from enum import StrEnum
from decisionroom import Case, Policy


class Route(StrEnum):
    REVIEW = "review"
    ROUTINE = "routine"


@dataclass
class Inspection:
    repairs: int
    urgent: bool


legacy = Policy(
    domain="maintenance",
    version=1,
    facts=Inspection,
    routes=Route,
    metric="repairs",
    flag="urgent",
    stop=101,
    cases=(Case("Urgent", Route.REVIEW, flag=True), Case("Normal", Route.ROUTINE, flag=False)),
)
modern = (
    Rules("maintenance", 2, urgent, repairs)
    .when("Urgent", urgent.is_(True), then="review")
    .when("Normal", then="routine")
    .build()
)
for n in range(101):
    for flag in (True, False):
        job = Inspection(n, flag)
        assert legacy.decide(job).route.value == modern.evaluate(job)
```

## Exchange linked decisions

Use the extended profile for ordered dependencies. Step names must be identifiers. The importer requires schema metadata for every decision and checks each local reference against the actual input columns. Forward references, cycles, remote references and multiple tables per decision are rejected. Keep models within 32 decisions and the XML size limit.

```python
from decisionroom.dmn import export_pipeline, load_pipeline

schemas = {
    name: {k: step.document[k] for k in ("domain", "version", "fields")}
    for name, step in desk.steps.items()
}
linked = load_pipeline(export_pipeline(desk), schemas)
assert linked.diagram() == (("risk", "review"),)
for name, step in desk.steps.items():
    step.diff(linked.steps[name]).prove_equivalent()
```
