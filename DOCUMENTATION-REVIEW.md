# Documentation review · Decisionroom M40

## Scope and decision

The M30 review compared the previous local guide with the public project guides linked below. The review asks whether a reader can install the package, predict a result, build a policy, diagnose a failure, integrate a decision and test a change. It covers the pages reviewed, without assuming a missing example on one page is missing from an entire project. Documentation sites can describe releases other than the installed benchmark versions. The timing comparison uses the versions in requirements-lab.txt.

| Reference | What a reader can learn there | Decisionroom change and how to verify it |
|---|---|---|
| [Rule Engine](https://zerosteiner.github.io/rule-engine/) | A progression from simple matching to chaining, inspection, syntax, types, modules and debugging | A short first decision now precedes the detailed walkthrough. Search for conditions, hit modes, compilation and overlap recovery in the offline handbook. |
| [business-rules](https://pypi.org/project/business-rules/) | How application variables, UI field choices, actions and JSON rule definitions fit together | The purchase-order dataclass, inferred columns, Studio grid and pipeline show how inputs reach application code. The guide keeps application side effects outside the evaluator. |
| [durable_rules](https://pypi.org/project/durable-rules/) | Small, concrete event examples followed by more involved fact handling | The opening example is a single maintenance decision. The composition guide then passes one decision into another. Durable event processing remains outside Decisionroom. |
| [pyDMNrules](https://pydmnrules.readthedocs.io/en/latest/) | Parameter, result and error contracts for loading and executing tables | The API tables and DMN subset guide document accepted input types, outcomes, expected failures and the original schema needed for a round trip. |
| [SpiffWorkflow](https://spiffworkflow.readthedocs.io/en/latest/) | Conceptual material, an example application, integration, data, exceptions and supported elements | A complete procurement example links intake, analysis and regression review. The interchange guide describes the supported and unsupported DMN elements. |
| [Viewflow](https://docs.viewflow.io/) | Search and navigation across task areas in a larger ecosystem | The local HTML edition has chapter links, searchable prose and code, code copying and small-screen navigation. No site or search backend is required. |

## M40 acceptance review

The comparison above carries forward the previous source review. This round measured the local reader tasks below. Each row earns one point if the documented workflow has corresponding passing evidence. This is an internal checklist. Independent usability, translation and accessibility certification remain unmeasured.

| Task | Evidence | Result |
|---|---|---|
| Get started offline | A clean installation from the wheel ran the README and handbook | Pass |
| Understand priority | Chapter 6 checks why a matching row loses to urgency | Pass |
| Work with partial information | Procurement and maintenance examples verify influential inputs and cost ordering | Pass |
| Author and refactor a policy | Class syntax, field inference, typed operators and equivalent simplification | Pass |
| Diagnose an invalid edit | Rejected UNIQUE policy, concrete conflict and browser highlights | Pass |
| Migrate | Legacy finite-domain comparison, multi-output and linked DMN round trips | Pass |
| Operate and recover | Approval gates, canary, correction, historical query and rollback | Pass |
| Find exact API calls | Generated signature index checked against CPython 3.12, Markdown guide links checked | Pass |
| Navigate offline | Chromium verified 11 chapters, 36 Python blocks, filtering, navigation and 390-pixel width | Pass |
| Prevent stale examples | All 36 Python examples executed on five interpreter builds and the clean installed wheel | Pass |

**10 of 10 internal checks passed.** M30 had 21 Python blocks across six chapters. This edition adds cost-aware questions, a disputed-decision walkthrough, production boundaries, a CLI contract, migration recipes and a reference generated from runtime signatures. Run python -S verify.py from the source folder. The optional browser tests use Playwright and Chromium. Shell commands and explanatory prose are outside the Python block runner.
