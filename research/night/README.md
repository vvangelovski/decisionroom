# M40 phase 1 · policy intelligence

Protocol frozen before runs. Research only. Independent integer model, contiguous axes from zero, conjunctions and ordered FIRST rows. Equality of outcomes includes gaps but excludes explanations. Exact claims apply only to the supplied finite universe and enumerated edit grammar. Fail closed on insufficient budget. Compare engines separately. Retain counterexamples even if the contract allows them.

1. For x in 0..2, rows x=0, x=1 and x≤1 return 1, fallback 0. Expect 110. Enumerate every ordered subsequence and every deletion of conditions within retained rows. Minimize rows then conditions, keep all ties. Expect two rows (broad plus fallback), versus three after greedy reverse deletion. Test deletion of one condition separately and distinguish impossible conjunctions from priority shadows. Compare an all-pairs UNIQUE overlap explanation to the documented single issue witness. Detect wrong fallback, simultaneous removal of individually redundant guards and insufficient budget.
2. On x in 0..3, y,z in 0..1, accept iff x≥3 or y=z=1. From zero, fewest fields gives (3,0,0), least distance (0,1,1). Enumerate every destination with locks and no solution. Generate adjacent outcome transitions on every slice, contrast seed probes with complete coverage. A strict threshold mutant must lose the x=3 singleton route. Reject a truncated search as inconclusive.
3. For risk x≥2 lowered to x≥1 on 0..2, block iff risk and no exemption. Compare directed dependencies, local and downstream impacts and minimum policy edits for the specified exception at (1,0). Pointwise expectation is two risk changes and just one final change. Compare old and corrected knowledge over three effective dates with a one-day overlay. Catch a leaked correction and ignored exemption.
4. Red team a one-point policy returning integer 1. Under a type-sensitive expectation True differs from 1. Test verify_cases, release verification, nearest and alternatives with exact and wrong controls. Separate this proposed type contract from documented requirements. Replay a receipt missing facts against docs/04-reference.md (ValueError on content mismatch). No changes to engine or older evidence.

## Derived summaries and dependency challenge

Generate text directly from pointwise differences. Verify the exact block witness. On a full rectangular integer space an axis influences an output iff some adjacent edge on it changes output (walk between any two differing values). Expect x alone upstream, x and exemption downstream, and exemption alone after lowering the threshold to zero. Contrast with references still present in the rule. For condition cores and deletion searches also check explicit shape limits. Extend the single-point probe to false versus zero to test symmetry.

## Seed blind spot and tied threshold edits

On a 3×3 square with seed (0,0), expect x≥1 AND y≥1 to agree on seed-axis samples and the first positive witness with the incorrect x=1 AND y=1. Exhaustion should distinguish (1,2), (2,1), (2,2). For x≥2 OR y≥2, request acceptance at (1,1). Lowering either threshold to one costs one edit and admits exactly one additional point beyond the request. Both solutions must survive ranking. One wrong expectation about tied spill or seed coverage should fail this check.

## Runnable review

Base 2821796, research/overnight-1230. Run from repository root with Python 3.13 in the existing offline environment. The two comparisons below use separate interpreters. Check each exit code. The last part of the output records open observations. A successful process does not certify those observations as correct behavior.

```sh
set -e
export PATH=/runstate/home/tools/bin:$PATH RUFF_NUM_THREADS=1
PYTHONHASHSEED=13 python -B -S -m research.night.replay >/tmp/night-review-a
PYTHONHASHSEED=91 python -B -S -m research.night.replay >/tmp/night-review-b
cmp /tmp/night-review-a /tmp/night-review-b
cmp /tmp/night-review-a research/night/hardened.txt
sha256sum research/night/hardened.txt
python -B -S -c 'from test_matrix import TestMatrix
from test_m40 import Features
for name in ("test_first","test_coverage","test_unique","test_shadow"): TestMatrix(name).debug()
Features("test_simplify").debug()'
ruff check --no-cache research/night
ruff format --check --no-cache research/night
mypy --strict --cache-dir=/tmp/night-types research/night
git diff --check 2821796
git diff --name-only 2821796
```

For isolated reproduction run `python -B -S -c 'from research.night.replay import probes; probes()'`. For one study run `python -B -S -c 'from research.night.test_policy import PolicyStudy; PolicyStudy("test_blind_spot").debug()'`. Other names are test_minimum, test_conditions, test_edits, test_changes and test_history. No production imports in toolkit.py. adapter.py isolates dynamic calls, whose production signatures are outside the strict typing result.

## Using the toolkit

Supply unique row names, valid nonnegative axis indices, in-domain integer literals and a nonempty ordered policy. Use the same full Cartesian space and order throughout. The code assumes well-formed research inputs. It does not validate arbitrary documents. The operations are pure except for the caller-supplied downstream function, which must be deterministic.

```python
from research.night.toolkit import Row, domain, values, boundaries, minimum, edits

space = domain(3)
rows = (Row("high", ((0, ">=", 2),), 1), Row("other", (), 0))
out = values(rows, space)
assert out == (0, 0, 1)
assert boundaries(space, out) == [(0, (1,), (2,))]
assert minimum(rows, space) == [rows]
assert edits(space, out, (0,), 1) == [(2,)]
```

Each term holds an axis index, one of ==, >=, <= or >, and a literal. domain caps products at 64. minimum checks up to eight rows with eight terms each, subject to the candidate cap. For k guards a row offers 1 + 2^k choices counting deletion. Discard the empty policy. For 1,1,1,0 guards this gives 53 candidates. Exhaustion at 52 gives no conclusion. minimum and retune default to 256 candidates and cap at 4096. retune searches literal substitutions on the original axes, preserving order, operators and outputs. A solution lists collateral final changes outside the requested point. An empty list means no feasible edit within the grammar. Exhausted is a separate exception. These bounds assume the supplied tiny fixtures.

## Bounded findings

* For 110, a single constant row cannot realize both outcomes. The broad row and fallback meet that lower bound. Reverse greedy deletion removes the broad row first and retains three. Equal duplicate rows also demonstrate ties. No claim about arbitrary rewritten rules.
* Two copies of x≥1 are each removable. Deleting both changes x=0. contradictions returns minimal unsatisfiable conjunctions by inclusion. x≥2 and x≤1 contradict one another even after removing a tautology. A late feasible row is priority-shadowed. Three matching row pairs are present and a single conflict core is sufficient to explain one UNIQUE failure.
* edits compares all 16 destinations for 16 origins, two targets and three lock choices. nearest prefers one edit of distance three, alternatives prefers two of total distance two. Nine adjacent transitions exist. Six lack a sampled endpoint. The separate square has six seed cases. Changing just y≥1 to y=1 escapes them and loses (1,2) and (2,2). This concerns the initial suite and a custom mutation. No inference about strengthen or the built-in mutation operator set.
* retune finds two one-edit policies for the OR request. One admits (1,0) unintentionally, the other (0,1). A separate exemption pipeline masks one of two upstream changes. Setting risk threshold to zero removes x from semantic dependencies despite its syntactic presence. summary emits every changed point. The January 6 correction changes only January 2 at x=1 across nine historical records. The test compares two fixed knowledge instants, without simultaneous events.
* All results concern finite fixtures. Exhaustive comparison establishes the listed optima under the specified grammars. Calls to the local engine are empirical checks. No divergence from hand keys observed. Replaying under different hash seeds checks repeatability on one installation. The evidence hash covers the readable transcript, not every intermediate value.

## Ranked suspicions for independent review

1. **Business expectation false positive, higher impact, contract uncertain.** One integer field fixed at zero and one unconditional row returning integer 1 suffice. Matrix.verify_cases reports no failures for True and Release.verify returns ok. Integer 2 fails and integer 1 passes. False also matches 0. Review decisionroom/matrix.py verify_cases and decisionroom/release.py verify together. Decide if Python equality is intentional across wire types. A mistaken Boolean expectation could pass a release check. No real release was submitted.
2. **Target ambiguity, same possible root cause.** On that singleton nearest and alternatives offer an integer destination for True. Both reject unreachable integer 2 by returning no destination. Review target equality in matrix.py and analysis.py against docs/04-reference.md. Boolean targets lie outside the declared scalar output types. Determine whether rejection, no solution or Python equality is the intended contract.
3. **Receipt error classification, lower impact.** Drop only facts from a valid receipt. Matrix.replay raises KeyError before comparison. An intact receipt replays and replacing integer 1 with True raises ValueError. Review whether the documented ValueError for content mismatch covers missing members. No incomplete receipt was accepted.

The greedy gap, one representative issue and partial boundary coverage are documented limitations, not ranked engine defects. See docs/06-explain.md and docs/04-reference.md. No proposed fix was applied. Deferred checks include aggregate targets, larger domains, arbitrary expressions, external runtimes and full repository verification.

The original `evidence.txt` records the pre-fix probes. CI compares against `hardened.txt` to require type-sensitive matching and a ValueError for incomplete receipts.
