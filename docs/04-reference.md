# API reference

## How a decision runs

A schema defines legal inputs. Each ordered row tests a conjunction of conditions. Every matching row supplies one result. A hit policy decides which results to use. The uncompiled interpreter, compiled plan and receipt generator accept the same typed records. The explanation path evaluates rows independently so it can name every match.

| Entry point | Input | Return or effect |
|---|---|---|
| decisionroom.Matrix | JSON-compatible document | Indexed table. Construction checks shape, field bounds and condition types |
| Matrix.document | Property | Fresh JSON-compatible copy. Edit it, increment version and construct another table |
| check(limit=50000) | Optional state budget | cells, states, issues and unreachable rule names |
| publish() | No arguments | Same table after validating coverage. It never writes a release |
| evaluate(facts) | Mapping or dataclass instance | Selected scalar or tuple |
| decide(facts) | Same | Outcome with value, matches, selected, evidence and explain() |
| replay(evidence) | Receipt dictionary | Recomputed Outcome. Raises ValueError on a policy or content mismatch |
| partial(facts) | Mapping containing any subset | Possible outcomes, influential fields, next question and known value or MISSING |
| compiled() | Published or valid table | Compiled evaluator with evaluate and batch |
| Pipeline(**steps) | Named matrices in dependency order | decide returns a read-only mapping of step names to Outcomes |

For incomplete records omit unknown keys or set them to MISSING. An explicit None is invalid. A partial decision has no complete receipt. Obtain a full decision before recording evidence.

## Schema and condition syntax

A document requires domain, version, fields, rules and mode. Version is a positive integer. Each row has name, when and then. Each test is a three-item list containing a field name, operator and literal. Rules must have distinct nonblank names. Use a nonempty list of values for membership.

| Builder | Wire type | Accepted facts |
|---|---|---|
| integer(name, low, high) | integer | Python int excluding bool |
| boolean(name) | boolean | True or False |
| money(name, low, high, scale=2) | decimal | Decimal or decimal string, up to 18 integer digits and the declared scale |
| calendar(name, low, high) | date | date or canonical YYYY-MM-DD, excluding datetime |
| category(name, *choices) | category | One of up to 1,024 distinct, nonempty strings |

Use is_, is_not and one_of for equality, inequality and membership. On ordered columns use <, <=, > or >=. Pass separate conditions to when. Python and, or and chained comparisons force truth testing and are unsuitable for building a rule. Separate rows can express alternatives. Check overlaps when using unique.

Rules.for_model resolves trusted dataclass annotations. Supported fields include int, bool, Decimal, date, string Literal and StrEnum. By default integers span signed 64-bit values, dates span Python's full date range and decimals allow 18 integer digits and two fractional places. Annotated with Bounds narrows the domain. Use explicit builder variables for the most precise static type checking. Runtime-inferred names are dictionary keys. No model code is loaded from a Studio export.

| Mode | Selection | No matches |
|---|---|---|
| first | Earliest matching row | Error |
| unique | Exactly one matching row, even when multiple results agree | Error |
| collect | Tuple of results in source order, preserving duplicates | Error |
| count | Number of matching rows | Error |
| sum, min, max | Aggregate all matching integer results | Error |

An unconditional row participates in every aggregation. Use a zero-weight fallback for sums. A fallback in count adds one even when other rows match. A published unique table needs mutually exclusive, exhaustive rows.

## Analysis and tests

| Method | Contract |
|---|---|
| diff(other) | Exact count of changed inputs, total cardinality, grouped regions, witnesses, new conflicts and symbolic state count. Includes gaps and unique overlaps as observable outcomes |
| compare(other, facts) | Two results for one record |
| comparator(other) | Reusable callable returning both results from one validation |
| impact(other, records) | Ordered changes containing zero-based index, before and after |
| nearest(facts, target, locked=()) | Minimizes changed fields first, then total distance. Returns one answer or None |
| alternatives(facts, target, count=3, costs={}, directions={}, locked=()) | Ranks by weighted distance, then changed fields and encoded value order. Returns zero to 50 answers with replayable receipts |
| boundaries(facts) | Generates adjacent points, bounds and terminal witnesses |
| verify_cases(cases) | Returns indexed failures for pairs of facts and expected output |
| generate_tests(seed=None) | A regression suite with cases, coverage(), mutations(), strengthen() and export_pytest() |

Costs must be positive integers. Directions are increase and decrease, with equality allowed. Apply them only to ordered columns. Locked fields never change. If the target already holds, the cheapest answer is the original record. Invalid objectives or unsupported constraints can raise ValueError. Distances use one step per integer unit, smallest fixed decimal increment, day or categorical switch.

Diff requires equal schemas. It compares outcomes, ignoring row names, versions and evidence. Regions group completions that share the same pair of residual rule masks. Each group includes a count and one witness, and may contain disconnected intervals. A new overlap is reported for a change from another outcome into an overlap. Two already-invalid overlapping regions can compare equal. Check each draft separately.

## Batch execution and history

| Entry point | Use |
|---|---|
| batch(records) | Lazy ordered map over complete facts |
| compiled().batch(records, workers=1, chunk_size=4096, backend="auto") | Bounded parallel submission, result order preserved |
| prepare(records) | Encode and retain a column snapshot and baseline outputs |
| snapshot.index(*fields) | Prebuild value-to-record indexes for later use |
| snapshot.preview(other, incremental=True) | Return total, examined and changes. Set incremental=False for the full prepared scan |
| Registry(path, reviewers=..., operators=..., quorum=1) | Open a local history. Use one connection per thread and close it |
| submit(matrix, actor, reason) | Append a validated policy with a higher version |
| approve(domain, version, actor, reason) | Record a distinct non-author review |
| activate(domain, version, actor, reason, expected=...) | Check authority, active version and current quorum in one write transaction |
| activate(..., rollback=True) | Return to a lower previously activated version with its original votes |
| current(domain), get(domain, version=None), history(domain) | Read active number, selected table or ordered event metadata |

The registry accepts a trusted caller's identities. Replacing the configured reviewer list changes which previous votes count. Expected version detects a different active version. It cannot detect an intervening release followed by rollback to the same version. Direct database administrators remain trusted.

## Runtime limits

The schema permits at most 64 fields and 256 rows. The default symbolic state limit is 50,000. Coverage, partial and pairwise comparison also cap their transition work at five million. The weighted search has a two-million work limit. Excess work raises an exception. Reducing the input domain, splitting a policy or pinning known facts can help. A failed proof never establishes equivalence.

## Matching expected results and targets

Use the exact built-in result type returned by evaluate. Matrix.verify_cases, release business expectations, nearest, alternatives and the corresponding Outcome helpers distinguish integer 1 from True and 1.0. Collect requires a tuple with matching element types and order. The why_not method compares the requested target with each individual rule result.

When upgrading, convert stored expectations to the policy's declared result type after checking their meaning. For example, use the integer 1 for a score of one. A mismatched expectation is a case failure. A target of the wrong type has no matching destination.

For Matrix.replay, retain the full JSON receipt dictionary including facts. Missing facts and non-serializable content now raise ValueError. Callers handling malformed receipts should catch ValueError even if they previously caught KeyError or TypeError.
