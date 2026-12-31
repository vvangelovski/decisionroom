# Offline comparison specification

All external rows are unexecuted proposals. Local references identify prior context only. No product capabilities, compatibility or performance inferred. REPORT.md references below refer to base 2d60e7a. The plain Python scan is the only implemented comparator here.

Use oracle.CASES in declared order. For each domain, version and index retain typed facts, policy hash, exact expected string, observed string or failure kind, row identity if exposed, adapter revision, runtime version and whether precedence was emulated. Compare each point and the exact changed indices in evidence.txt. Require identity on self comparison and detection of each swapped priority witness. Separately test missing fallback and multiple hits under UNIQUE. Never map errors or absence to a fallback route. Keep unsupported, adapter failure, exhausted budget and disagreement distinct. Reduce discrepancies to the first point and remove rows or tests only while both inputs remain valid and the mismatch persists.

| Candidate | Proposed mapping and distinguishing check | Local context |
|---|---|---|
| Camunda DMN | Submit default XML plus explicit schema. Compare FIRST overlap and UNIQUE rejection. Separate generated IDs from values. | REPORT.md 45–48 mentions FEEL, insufficient for table parity |
| Drools | Translate each predicate, retain original row index and record all firings. Check if a lower priority action overwrites index 11. Report explicit winner reduction separately. | REPORT.md 45–48 |
| OpenL Tablets | Propose one sheet per version, typed columns and explicit row rank. Distinguish wildcard from empty input with index 0. | No matching reference found in docs, README.md or REPORT.md |
| GoRules | Propose a single decision node per policy with ordered rows. Check both outcomes at the procurement threshold when both flags hold. | Same local search gap |
| business-rules | Capture actions per input in a fresh list. Test whether both actions appear on overlap before applying any adapter reduction. | REPORT.md 31–32 |
| rule-engine | Evaluate a predicate per row and record the truth vector. Score first-hit reduction separately from expression agreement. | REPORT.md 31–32 |
| Plain Python | Direct ordered conjunction scan and independent digit keys. Check all 240 typed outcomes. | oracle.py and test_study.py |
| Django | Propose isolated stored facts keyed by version and index. Check typed readback before routing, then replay leap-day records under both cutoffs. Separate persistence from decision semantics. | REPORT.md 67–71 |

Require an independently reviewed mapping before labeling any native equivalence. No installations, external executions or scheduled work are part of this study.
