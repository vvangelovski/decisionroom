# M40 finite policy verification

## Protocol fixed before the studies

All claims concern small finite fixtures. Exhaustion gives no conclusion. No production minimizer or question strategy is replaced.

### A. Minimum equivalent subtable

Use up to six integer axes starting at 0, at most 32 points, six named rows and six tests per row. Test literals are legal integers. Rows are ordered conjunctions of ==, !=, >=, <=, < or > on one axis at a time. Outputs are exact integer or string values. FIRST chooses the earliest match. UNIQUE rejects multiple matches even with equal results. Distinguish typed results, gaps and overlaps. Preserve the domain name, complete ordered axis declarations, mode and retained row names, outputs and relative order. Treat version as provenance (production simplification increments it). Track all match and selected-name traces separately.

Delete rows and individual predicates, keeping a nonempty subsequence. No synthesis, substitutions or reordering. Minimize (rows, predicates), then choose the lexicographically first tuple of original row indices and retained test indices. Report ties. Before materializing choices, compute the product of (1 + 2^guard count) minus one. Refuse above budget or 4096. Check a second way by deleting bits in a flat row/test mask with a separate cap. For x in 0..2, x=0, x=1 and x<=1 route to 1, default 0. Expect 110, optimum broad plus default versus greedy three. A constant single row cannot give two different valid outputs. Include equal rows, priority flips, impossible clauses, overlap and gap controls. Never simplify an invalid table in production. Unsupported modes and shapes remain explicit.

### B. Destination and evidence oracle

Restrict actual v3 maintenance and procurement documents to tiny complete products straddling thresholds. Two values per field, including adjacent cents and days. Hand derive routes in business order from the flags, count, category, price and date. Also use a synthetic integer policy where changing one field by three competes with two changes of one, plus a redundant axis. Rank feasible points by distance times positive weights, changed-field count, then lexicographic encoded coordinates. For nearest use changed count then unweighted distance, checking optimality without requiring a particular tie choice. Locks forbid change. Directions allow equality. Empty results mean unreachable only for completed searches. A matching origin must come first. Wrongly typed targets must not alias valid ones.

Search all subsets and all compatible completions for the first smallest sufficient certificate. Compare greedy low-cost questions separately. Challenge with a wrong distance objective, ignored locks, Boolean/integer equality and an omitted fact. Check exact receipts and rerun independently. No claim about arbitrary domains, untested policies, global questionnaire optimality or real-world recommendations.

### Additional conjunction control

On integer axes x,y each 0..1, accept just (1,1) by x>=1, y!=0 and y>0 together, else reject. The hand vector is 0001. Any single comparison misses dependence on one axis. Expect two equally short two-rule, two-test tables because the y comparisons coincide. Confirm the original row/test index tie break, reject a one-test mutant and check the independent enumerator refuses over 12 bits.

## Operator examples

Use Python 3.13 from the prepared environment and run serially from the repository root. No installations or services.

```sh
set -e
export PATH=/runstate/home/tools/bin:$PATH RUFF_NUM_THREADS=1
PYTHONHASHSEED=11 python -B -S -m research.policy.replay >/tmp/policy-11
PYTHONHASHSEED=73 python -B -S -m research.policy.replay >/tmp/policy-73
cmp /tmp/policy-11 /tmp/policy-73
cmp /tmp/policy-11 research/policy/evidence.txt
sha256sum /tmp/policy-11
mypy --strict --no-incremental --cache-dir=/tmp/policy-clean decisionroom
mypy --strict --cache-dir=/tmp/policy-inc research/policy test_policy_types.py
ruff check decisionroom research/policy test_policy_types.py
ruff format --check decisionroom research/policy test_policy_types.py
python -B -S signatures.py --check
```

```python
from research.policy.exact import apply, cost, minimize
from research.policy.test_minimum import trap
from research.policy.oracle import problems, rank

answer = minimize(trap, budget=53)
assert answer.status == "optimal"
assert cost(answer.winners[0]) == (2, 1)
assert [r.name for r in apply(trap, answer.winners[0]).rows] == ["wide", "other"]
assert minimize(trap, budget=52).status == "inconclusive"

problem = problems[-1]
space = problem.points()
assert rank(problem, space, space[0], 1, (), {}, {})[0].coords == (0, 0, 1, 1)
assert rank(problem, space, space[0], 1, ("x", "y"), {}, {}) == []
```

Use minimize on well-formed research dataclasses. The shape and candidate checks run before expansion. Only an optimal status permits selecting a plan. The flat checker in test_minimum.py independently iterates integer masks with absent-row guard bits cleared, deriving outputs by direct comparisons and cost by bit counts. It compares all optima to hand keys. No production simplification code supplies expected results. Each plan is a tuple of (row index, retained predicate indices), starting at zero. The first result in a tie is canonical. Candidate counts include edits pruned as more costly. Minimizing error behavior preserves invalidity where declared and does not repair the table.

## Findings and boundaries

For the three-point trap the 53 legal plans give an optimum of two rows with one guard. One unconditional row is constant and a single conditional row cannot cover both routes. Greedy removes the broad row and retains three rows with two guards. Matching traces change on 0 and 1. The duplicate-row case has two optima and loses a match at 0. Priority reversal and integer-to-string substitution break equivalence. The two-axis check confirms both minimal predicate choices. The nine fixtures include invalid drafts, where ordinary publication and simplification cannot provide a comparison. The production version increment is intentional. Selected and matching names are checked independently of result equivalence.

The independent oracle in oracle.py and deletion module exact.py import no Decisionroom code. adapter.py alone connects the studies to production. Business products use v3 rows with restricted schemas. Maintenance uses repairs 1–2, press or pump and 749.99–750.00. Procurement uses bids 1–2, new or approved and 1999.99–2000.00. Both span both flag values and Dec 31 2025 through Jan 1 2026. Coordinate distances are meaningful only on these contiguous lists and binary categories. The synthetic product accepts x=3 or y=z=1 with unused w. All origins and in-policy targets run with unit costs and no locks, then one lock (urgent, high or y). The locked alternatives also weight cost, bids or x by two, limiting movement to increasing cost, decreasing bids or increasing x respectively. Locked fields carry weight three without affecting feasible cost. Nearest uses locks alone.

| Product | Query combinations | Empty alternative sets | Queries containing ties | Destinations |
|---|---:|---:|---:|---:|
| Maintenance | 192 | 40 | 116 | 1408 |
| Procurement | 192 | 32 | 124 | 1408 |
| Synthetic | 128 | 8 | 108 | 1344 |

All 512 nearest results and full and top-three alternative queries agreed. A tie means at least two feasible points share cost and edit count. The tests replay returned receipts and check changed fields. A deliberately count-first ranking prefers 0300 instead of 0011 from 0000 in wxyz order. Ignoring x and y locks invents a feasible solution. Loose equality invents True destinations. At the all-high point, asking cheap y and z suffices while x alone gives the minimum cardinality certificate. The 96 shortest certificates come from separating each origin from every differently routed point. Empty search under a completed enumeration differs from exhausted production budgets, which raised errors. No new engine discrepancy was observed here.

Evidence hashes cover sorted origin, value and certificate JSON plus the ordered target, lock and rank representations. Other checks run as assertions. Hash agreement verifies repeatability only. The experiments do not establish global behavior outside these products or optimality of greedy question cost. The package check covers the optional plugin against its small runtime protocol. The regression uses a stand-in fixture registrar. It does not exercise a real pytest installation.
