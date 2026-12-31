# Finite policy verification at M40

These opt-in Python 3.12+ modules use the standard library and local source. They do not change production evaluation or simplification. Run from the checkout root.

```sh
PYTHONHASHSEED=11 timeout 30 python -B -S -m research.dvp.replay >/tmp/dvp11
PYTHONHASHSEED=73 timeout 30 python -B -S -m research.dvp.replay >/tmp/dvp73
cmp /tmp/dvp11 /tmp/dvp73
timeout 30 python -B -S -m unittest research.dvp.test_tables research.dvp.test_choices research.dvp.test_generation
timeout 30 python -B -S signatures.py --check
timeout 30 mypy --strict --no-incremental --cache-dir=/tmp/dvp-clean decisionroom
timeout 30 mypy --strict --no-incremental --cache-dir=/tmp/dvp-clean research/dvp
timeout 30 ruff check decisionroom research/dvp verify.py
timeout 30 ruff format --check decisionroom research/dvp verify.py
```

## Compare revisions and choose a deletion

```python
from research.policy.exact import Table, Row, apply
from research.dvp.tables import optimize, certify, compare, replay

old = Table(
    "review",
    (("x", 3),),
    "first",
    (
        Row("early", ((0, "==", 0),), 1),
        Row("middle", ((0, "==", 1),), 1),
        Row("wide", ((0, "<=", 1),), 1),
        Row("other", (), 0),
    ),
)
solution = optimize(old, budget=53)
assert certify(old, solution)
new = apply(old, solution.winners[0])
delta = compare(old, new, audit=True)
assert replay(old, new, delta, audit=True)
assert delta.summary() == {"trace": 2, "same": 1}
assert compare(old, new).status == "equivalent"
print(delta.explanations()[0])
```

Use typed Table objects from research.policy.exact. Axes have unique identifier names and values 0 through size minus one. Conditions AND together zero-based axis comparisons against in-domain integers using ==, !=, <, <=, > or >=. Names identify unique rows. FIRST selects the earliest hit. UNIQUE overlap and gaps have no selection and distinct error keys. Outputs distinguish integers from strings. Each argument is one revision. Align the same domain, mode and axes by name, accepting permutations. Events use the old axis order, last axis fastest. Outcome differences take precedence over trace-only differences. Audit adds the ordered matching and selected names. Explanation comparisons show these identities, excluding predicate text, internal execution steps and serialized receipt bytes. A witness is the first relevant difference. Inconclusive has no events and proves nothing.

Deletion preserves schema, row order and at least one row. Minimize rows then total predicates, returning every tie sorted by original row and condition indices. The example needs two rows for outcomes, three under greedy simplification and four for audit. The independent checker enumerates a flat bit mask with separate comparison logic. It rejects missing ties. Invalid schemas raise ValueError. Use at most six axes, rows and tests per row and 32 points. Optimization also caps rows plus predicates at 12 and plans at 4096. Budget 52 cannot cover the example. Proof replay recomputes observations against supplied tables. It does not authenticate provenance.

## Check alternatives and questions

```python
from research.policy.oracle import problems
from research.dvp.choices import Request, solve, verify, minimum, check_minimum, explain
from research.dvp.fixtures import generate, failures
from decisionroom.examples import example

maintenance, procurement, synthetic = problems
q = Request(maintenance, maintenance.points()[0], "safety", locks=("urgent",))
assert verify(q, solve(q))
print(explain(q, hidden=("urgent",)))
end = Request(synthetic, synthetic.points()[-1], 1, costs={"x": 2})
assert minimum(end, weighted=True) == (("x",), ("y", "z"))
assert check_minimum(end, minimum(end))
assert not failures(example(procurement.name), generate(procurement.name))
```

Use the three unmodified 32-point fixtures in research.policy.oracle. Business edit domains are narrowed around thresholds. Full enumeration checks typed outcomes, coordinate distances, positive integer weights per step, locks and non-strict directions on ordered axes. Ranked results sort by cost, count and coordinates. Nearest accepts locks alone and permits all count-first then distance ties. Budget measures points required for certification. Below 32 the wrapper declines to answer. Impossible requires an empty feasible set. The oracle checks facts and ranks independently. Receipt bytes are checked structurally against a fresh engine decision with canonical JSON, so shared engine receipt defects remain possible.

Evidence enumerates every subset separating the present outcome from all other outcomes, independent of edit restrictions and target. Each question costs its weight once. The second check asks Matrix.partial about every subset. At the all-high synthetic point x alone suffices. At price five, y and z together are cheaper and the greedy sequence uses two questions. This is pointwise sufficiency, not an optimal adaptive interview.

See [route snapshots](routes.txt). Explanations show up to two ranked alternatives and distinguish absent targets from joint constraints. Hidden fields are omitted from assignments and restrictions. Output labels, target, route names, counts and costs remain visible and may permit inference. Do not treat display filtering as anonymization. Visible evidence may be incomplete and supports the outcome rather than unique rule identity.

## Probe regressions

```python
from research.dvp.mutants import census, strengthen, query_census

suite = strengthen(old, ((0,),))
assert suite == ((0,), (2,))
assert all(f.status != "surviving" for f in census(old, suite).values())
print(query_census(end, (), budget=0)["lock/x"])
```

Generation reads the two shipped example documents and varies one field around a fixed anchor. It uses ±1 integer, cent or day at the current thresholds, all categories and both flags. Omission uses partial evaluation. The independent business formulas use representatives of every outcome region for that missing field in these examples. Revisit these assumptions for new schemas. Canonical keys collapse duplicate assignments.

Each mutant ID denotes a single syntactic edit, including adjacent row swaps, operator replacements, valid neighboring thresholds, one lock toggle or one cost increment. A kill requires a fixture difference. A survivor has a concrete difference outside the suite. Equivalence requires complete finite agreement. Insufficient classification budget without a kill yields inconclusive. The budget covers additional domain classification, with supplied tests checked first. Constraint mutations compare full ranked responses for a fixed target over origins. Strengthening adds output witnesses in generation order. No claim extends beyond these products, edits or policies.
