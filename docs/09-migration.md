# Migrate and automate

## Choose a migration boundary

| Existing application | First pilot | Acceptance test |
|---|---|---|
| Python conditionals or rule-engine | Extract one pure routing function. Declare precise input bounds and preserve branch order | Compare both functions on historical facts, boundary values and invalid inputs |
| business-rules or durable_rules | Convert pure conditions into a table. Keep callbacks, state and retries in the host | Check route equality and verify that shadow execution has no side effects |
| Viewflow or plain Django | Call a pinned evaluator where the route is chosen. Persist the version and receipt with the business transaction | Run the same cases through old and new branches. Rehearse a rollback |
| SpiffWorkflow, pyDMNrules, Camunda FEEL or Drools | Inventory hit policies, numerical conventions and dependencies first | Run shared examples through both runtimes. Require a reviewed mapping for unsupported semantics |

No importer translates arbitrary Python, DRL or FEEL programs. Keep the original runtime for unsupported features. The local lab compares outcomes on synthetic policies. Its timings do not predict application latency.

## Check an extended table

```python
from decisionroom import Matrix
from decisionroom.examples import example
from decisionroom.dmn import compatibility, export_dmn, load_dmn

doc = example("maintenance")
doc["rules"][1]["when"] = [
    ["asset", "in", ["press", "pump"]],
    ["repairs", ">=", 2],
    ["repairs", "<", 5],
]
policy = Matrix(doc)
schema = {k: doc[k] for k in ("fields", "domain", "version")}
xml = export_dmn(policy, extended=True)
assert compatibility(xml, **schema)["supported"]
copy = load_dmn(xml, extended=True, **schema)
assert policy.diff(copy).prove_equivalent()
```

The extended profile adds literal lists, negated equality, bounded intervals, RULE ORDER and COLLECT with COUNT, SUM, MIN or MAX. Ordered collection uses RULE ORDER. Unordered collection without aggregation is rejected. Every published input must match a row. Check aggregate semantics, especially repeated values and the fallback, against the target runtime. A successful compatibility report covers this importer only. A table round trip can rename rows. Archive the original JSON.

## Exchange multiple outputs

```python
from decisionroom.dmn import export_context, load_context

priority = policy.document
for index, row in enumerate(priority["rules"]):
    row["then"] = index
bundle = export_context(route=policy, priority=Matrix(priority))
columns = load_context(bundle, **schema)
job = dict(urgent=True, repairs=0, cost="1.00", inspection="2026-01-01", asset="pump")
assert {k: m.evaluate(job) for k, m in columns.items()} == {"route": "safety", "priority": 0}
```

Use one to 32 named outputs with the same conditions, field schema and FIRST or UNIQUE policy. Each column becomes a separate table. This is a multiple-output grid. Arbitrary FEEL contexts are outside this profile. Linked decisions have their own example in Composition and interchange.

## Command contracts

Run python -m decisionroom or the installed decisionroom command. Paths are UTF-8 JSON. Pass paths as separate arguments. Use a fresh output path when redirecting results.

| Command arguments | Result |
|---|---|
| init maintenance or init procurement | Example policy on stdout |
| check PATH | Publish validation and reachability for one policy or all immediate JSON files in a directory |
| inspect POLICY | Complexity, issues and removable or subsumed rows |
| test PATH | Mutation report from generated tests. Inspect score and survivors separately |
| explain POLICY FACTS | Explanation, evidence and a sufficient subset for one complete object |
| partial POLICY FACTS | Possible results and influential fields for an incomplete object |
| diff BEFORE AFTER | Changed counts, grouped regions and witnesses. Differences alone exit successfully |
| simplify POLICY | Equivalent candidate with incremented version |
| benchmark POLICY DATA | Compiled batch duration in seconds with reference check. Use one object or an array |
| export-tests POLICY | Python source for pytest |
| studio | Starts the loopback editor |

Successful reports use exit zero. Input or policy errors return two with a diagnostic on stderr. Argument errors use argparse text. Run inspect on a failing check to find a witness. Generated tests embed the policy at export time. To check a replacement, keep historical expectations and pass them to verify_cases. In pytest, load the optional fixture with python -m pytest -p decisionroom.pytest_plugin and call checked_policy(document, cases) where cases holds pairs of facts and expected outcomes.

## Upgrade checklist from M30

1. Keep the old wheel, policy JSON, receipts and a consistent SQLite backup. Test the new wheel in an isolated environment.
2. Existing schedule-free registries can retain the activation path. Define a first schedule explicitly before using date-based resolution. No historical schedules are inferred.
3. Keep default DMN exchange for existing consumers. Opt in to the extended profile per integration.
4. Compare both engines on fixed fixtures, replay receipts and run the tutorial with assertions enabled. Run the CLI check on a directory containing policies only.
5. Switch the application after review. To revert, restore the prior application and compatible database snapshot together. Preserve any newer audit records separately.
