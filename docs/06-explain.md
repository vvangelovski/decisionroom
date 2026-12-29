# Explain a disputed decision

A maintenance planner expects quality review for a repair costing 750.00. Safety gets it instead. Start with the exact version that produced the receipt.

## Find the deciding facts

```python
from decisionroom import Matrix
from decisionroom.examples import example

policy = Matrix(example("maintenance")).publish()
job = dict(urgent=True, repairs=1, cost="750.00", inspection="2026-01-01", asset="pump")
receipt = policy.decide(job)
assert receipt.value == "safety"
assert receipt.minimal_evidence == {"urgent": True}
assert receipt.replay() == receipt
assert policy.partial(receipt.minimal_evidence).value == receipt.value
```

Here urgency alone guarantees safety. The other facts can take any legal values. A smallest sufficient subset need not be unique. The search returns the first minimum in the engine's field order and stops with an error after 4,096 subsets. An irrelevant fact is outside this certificate for this case. It can still matter elsewhere. Keep the full evidence for replay against a trusted policy.

## Distinguish a failed condition from a lower priority

```python
reasons = receipt.why_not("quality")
threshold = next(item for item in reasons if item["rule"] == "Threshold")
assert threshold["failed"] == [] and not threshold["selected"]
assert not receipt.how_to("quality", locked=["urgent"])
assert receipt.how_to("quality")[0]["changed"] == {"urgent": [True, False]}
```

Threshold matched. Immediate review took priority. This alternative is a sensitivity test. Never change a factual safety flag to force a different route. For aggregate modes, why_not lists individual rows returning the target. Use how_to to search for the combined result.

## Ask only for information that could still matter

```python
assert policy.questionnaire({"urgent": True}) == ()
order = policy.questionnaire({}, {"inspection": 8, "cost": 4})
assert order[-1] == "inspection"
```

Recompute the list after each answer. Positive integer costs rank influential fields, defaulting to one. The ordering is greedy. It makes no assumptions about the probability of each answer.

## Review a proposed edit

```python
analysis = policy.analyze()
diagram = analysis.diagram
assert diagram.evaluate(job) == "safety"
assert diagram.regions()
draft = policy.document
draft["mode"] = "unique"
broken = Matrix(draft)
review = analysis.review(broken)
assert not review["safe"]
assert len(broken.analyze().conflict_cores[0]["rules"]) == 2
shorter = analysis.simplify()
assert policy.diff(shorter).prove_equivalent()
```

The diagram orders fields by surviving rows, shares identical subtrees and removes unnecessary splits. Each path describes disjoint inclusive bounds. Omitted fields vary freely. Category bounds use declaration order. Limit region enumeration with regions(limit=100). An exceeded budget means the result is unknown.

The check returns one witness per issue kind. A pair of matching rows proves a UNIQUE conflict. Review compares a valid baseline against the draft over the full common schema. A safe change can still reroute cases. Examine changed counts and witnesses. Simplification tries deleting conditions and rows with an equivalence check after each edit. It preserves outcomes, can change explanations and has no guarantee of producing the smallest table.

## Repeat the investigation in Studio

1. Select Maintenance, set the five inputs above and run the case. Read the highlighted row and the applied conditions under the result.
2. Save checkpoint. Move Threshold above Immediate review, then use Compare case. The saved decision goes to safety and the draft goes to quality. The impact count always uses the original example as its baseline.
3. Restore and confirm. Clear removes the browser copy. Checkpoints persist as plain JSON in local storage for this origin, one per example. Use synthetic data only. Saving a checkpoint does not publish it.
4. In Edit grid, select a condition. Use Cell expression for suggestions and Enter to return. Previous and Next page through 32 rows at a time. Export TSV writes rows without headers. Paste at the first cell of a matching schema. A leading apostrophe protects spreadsheet-sensitive text on export. Use JSON for tabs, newlines, schema changes and lossless archival.
