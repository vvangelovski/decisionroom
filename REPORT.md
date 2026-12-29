# Decisionroom M31–M40 · Engineering and feasibility report

**Recommendation — pilot one bounded decision beside an existing application.** Compiled routing led every packaged Python adapter on both example domains. Handwritten branches remain the CPU baseline. The strongest reason to adopt Decisionroom is the combination of fast typed decisions, exact impact analysis and reproducible explanations in a standalone Python library.

Local preview 0.5.0.dev40. No publication, external deployment, production data or required third-party runtime dependencies. Tests and benchmarks use synthetic maintenance and procurement records.

## What shipped

| Milestone | Deliverable | Boundary |
|---|---|---|
| M31 | Reduced multi-valued diagrams with shared nodes, field ordering, disjoint paths, conflict pairs, subsumption, baseline review and equivalent simplification | Exact on supported finite schemas within budgets. Review runs a symbolic diff. Simplification is greedy. No persistent incremental proof cache |
| M32 | Nested dataclass and mapping expressions, field comparisons, derived facts, decimals, dates, collections and registered functions | Trusted Python execution. Symbolic guarantees apply to the bounded Matrix API |
| M33 | Extended DMN lists, intervals, inequality, ordered collection, aggregates, multi-output grids, linked decisions and compatibility diagnostics | Explicit subset. Extended documents tested internally. External round trips cover the default normalized tables |
| M34 | Effective date and knowledge timestamp, expiry, corrections, simulation, weekday and holiday shifts | Date granularity, caller-supplied timezone conversion and holidays |
| M35 | Why, why not, constrained alternatives, minimum sufficient facts and cost-ranked questions | Bounded subset search and greedy question order |
| M36 | Proposal review, selected-row and mutation gates, approval, shadow comparison, canary, rollback, retirement and storage protocol | Local SQLite or SQLite in memory. Host supplies identity and enforces the optional gate path |
| M37 | Specialized plans, coalesced mask ranges, date and result maps, incremental sessions and indexed threshold previews | Preparation has a cost. Full compiled evaluation wins for these small form records |
| M38 | Declarative tables, CLI, opt-in pytest fixture, generated tests and clean wheel | Strict typing checks cover the column builder and examples. Dynamic APIs have partial type coverage |
| M39 | Studio condition suggestions, keyboard editing, TSV, paged grid, applied facts, conflict highlights, local checkpoints and comparison | Local single-user editor. Historical date simulation is available in Python. Grid pages contain 32 rows |
| M40 | Multi-engine benchmarks, recovery drills, executable handbook, signature drift check and repeatable builds | Local workload evidence. Independent reader testing and real production trials remain open |

## Normalized routing

Median microseconds per decision. Each cell shows two fresh Python processes in run order. Lower is faster. The second run is the headline run.

| Adapter | Maintenance | Procurement |
|---|---:|---:|
| Handwritten Python | 0.139 / 0.140 | 0.198 / 0.215 |
| **Decisionroom compiled** | **0.573 / 0.476** | **0.480 / 0.478** |
| Decisionroom standard | 1.507 / 1.644 | 1.686 / 1.607 |
| rule-engine | 5.374 / 5.745 | 6.012 / 6.414 |
| business-rules | 6.185 / 6.070 | 6.738 / 6.595 |
| durable_rules | 19.916 / 19.368 | 21.392 / 19.507 |
| SpiffWorkflow DMN | 79.003 / 79.309 | 84.838 / 87.161 |
| pyDMNrules | 595.798 / 550.884 | 590.975 / 574.118 |

On the repeat run, the nearest packaged Python competitor took 12.1 times as long for maintenance and 13.4 times for procurement. The corresponding first-run ratios were 9.4 and 12.5. The 0.4 µs internal target remains open.

Each adapter received five integers per record. Each domain had 162 typed boundary cases and 162 seeded examples. Eight timed passes followed one excluded warmup in rotating order. Every output list had to match the expected routes. Imports, compilation and normalization are outside the timer. Events and richer results add work. The two Python DMN adapters consumed the same generated XML. See contest.py, contest-initial.json and contest.json.

### JVM cross-check

| Java 21 path | Maintenance µs | Procurement µs |
|---|---:|---:|
| Drools 7.74.1.Final | 4.231 | 3.212 |
| Camunda FEEL 1.19.3 | 70.743 | 37.604 |

The JVM used the same 324 records per domain from jvm/*.csv. Compare.java checks the full result list after every pass. Twenty warmups precede ten measured passes per adapter with alternating order. Drools inserts, fires and deletes in a reused session. FEEL evaluates a preparsed conditional expression. This is a cross-runtime check involving different work per call. It does not benchmark the complete Camunda platform or validate extended DMN interchange. Raw samples are in jvm/samples.csv.

## Typed workloads and persistence

Median microseconds per record. Routing and scoring use 10,000 typed cases and ten rotated measured passes. Impact uses eight passes. The final column takes the faster of two rule-engine formulations.

| Domain and task | Python | Standard | Compiled | Best rule-engine |
|---|---:|---:|---:|---:|
| Maintenance routing | 0.382 | 3.011 | 0.688 | 13.827 |
| Procurement routing | 0.434 | 3.022 | 0.741 | 17.271 |
| Maintenance scoring | 0.492 | 3.473 | 1.155 | 24.589 |
| Procurement scoring | 0.457 | 3.319 | 1.079 | 23.008 |
| Maintenance version comparison | 0.436 | 3.503 | — | 15.334 |
| Procurement version comparison | 0.466 | 3.502 | — | 18.889 |

Typed routing reached the sub-microsecond goal in both domains. M30 recorded 1.532 and 1.494 µs on earlier runs. These are historical comparisons on a shared machine. Full receipts cost 25.19 and 26.78 µs. The one-cent change rerouted 14 and 16 of the 162 boundary records. These rates are specific to the selected cases.

| SQLite path | Maintenance µs | Procurement µs |
|---|---:|---:|
| Plain Django | 222.77 | 248.48 |
| Decisionroom and Django | 226.83 | 319.18 |
| Viewflow Switch | 2,826.91 | 2,765.27 |

Plain Django won both runs in this table. The first two paths save and retrieve facts and a route inside a transaction. Viewflow persists a process and terminal task. The heavier lifecycle means the timing cannot establish a workflow feature advantage. Three measured passes followed warmup on 162 cases. See bench.py and results.json.

## Million-record stress test

| Measurement | Maintenance | Procurement |
|---|---:|---:|
| Compiled including generation, first implementation | 1.849 s | 1.829 s |
| Compiled including generation, revised implementation | 1.623 s | 1.695 s |
| Standard batch including generation | 4.125 s | 4.602 s |
| Prepare and index | 6.819 s | 7.270 s |
| Prepared scan | 620.64 ms | 706.48 ms |
| Indexed preview | 6.65 ms | 2.25 ms |
| Records examined | 6,665 | 2,500 |
| Decisions changed | 3,111 | 1,401 |

Each generation time is a single run. Indexed and prepared times are medians of five passes after warmup. This separate scenario moves the threshold by ten currency units. Every changed row is compared with a fresh scan and a separate oracle. Indexed previews took about 1/93 and 1/314 of the prepared scan time. Pay the indexing cost when many revisions are likely. Both 1.5 s generation targets and the maintenance 5 ms preview target remain open. Procurement met 3 ms. See million-initial.json and million.json. The initial files for million and results capture the earlier implementation before the final parsing and preview changes.

### Other probes

- One million existing records drawn repeatedly from the 162 fixtures took 0.662 and 0.673 seconds on serial CPython 3.12. Free-threaded 3.15 with two workers took 0.539 and 0.534 seconds, including startup. See parallel-*.json. Do not extrapolate these repeated-input numbers to fresh records.
- Each domain passed 5,162 independent route checks across the compiled evaluator, diagram and patched session. Decimal calculations agreed with a cents-based reference. The session patch took 2.30 and 2.31 µs. Compiled replacement took 0.85 and 0.79 µs. Prefer compiled replacement for these small records.
- The maintenance diagram used 14 nodes and 13 regions. Procurement used 13 nodes and 12 regions. A separate 64-Boolean priority table required 2,145 states for coverage in a median 3.06 ms. Arbitrary rule sets can be much harder.
- In each domain a child process exited during an uncommitted SQLite rollback. Reopening showed all eight committed events and version 4 active. Historical replay, rollback and retirement restored version 3. See scenarios.py and scenarios.json.

## Verification

42 standard-library tests and 36 Python documentation examples passed on CPython 3.12.16, 3.13.5, 3.14.11, 3.15.3 and free-threaded 3.15.3. The full Python 3.12 pytest run passed 97 tests including 53 generated cases and two fixture checks. The 42 tests are included in 97. An additional five legacy integration tests ran from the earlier local lab.

Coverage across the unit suite, generated tests, plugin and CLI smoke check reached 1,972 of 1,985 statements (99.35%) and 627 of 650 branches (96.46%). Each strengthened policy suite killed all ten generated non-equivalent mutants. This is a small policy mutation set. It does not measure arbitrary source mutations or validate business intent.

Ruff lint and formatting, package mypy checks, strict builder checks and two intentional type errors passed. The offline handbook and Studio browser walkthroughs passed. The installed wheel ran the 42 tests, 36 examples and Studio checks in a clean environment. Two controlled wheel builds were byte identical.

Wheel SHA-256 is 530456204cc73291414a82698fe7262aa6d34ad21e660768efd2ee01f202b2fc.

## Reproduce locally

Use the lab archive and CPython 3.12 with assertions enabled. The initial command uses the standard library alone. For the full checks install the versions in requirements-lab.txt in an isolated lab environment. The scripts overwrite measurements, so work in a fresh extraction. Run timings separately on a quiet host.

```sh
python -S verify.py
python verify.py --lab
python -S generate_cases.py
ruff format generated
python -m coverage run --branch --source=decisionroom -m unittest discover
python -m coverage run --append --branch --source=decisionroom -m pytest -q generated -p decisionroom.pytest_plugin
python -m coverage run --append --branch --source=decisionroom -m decisionroom init maintenance
python -m coverage json -o coverage.json
python -S million.py
python -S parallel.py
python contest.py
cp contest.json contest-initial.json
python contest.py
python bench.py
python make_guide.py
```

Run parallel.py again with each desired interpreter. The JVM harness expects Java 21 and three exported environment variables. Set DROOLS_BIN to the extracted binaries directory in org.drools drools-distribution 7.74.1.Final, FEEL_JAR to feel-engine-1.19.3-scala-shaded.jar from org.camunda.feel and MVEL_JAR to mvel2-2.5.2.Final.jar from org.mvel. Run (cd jvm && bash run.sh). The script excludes Maven integration and substitutes MVEL because the original distribution version failed on this Java runtime. No external binaries ship in the archive.

The optional durable_rules build used CC=gcc, AR=ar, RANLIB=ranlib, LDSHARED="gcc -shared" and CFLAGS="-fcommon". Browser tests need Playwright and Chromium. Set CHROMIUM to the executable and run handbook_test.py. Start python -m decisionroom.studio before browser_test.py. For a repeatable local wheel use setuptools 84.2.1 and wheel 0.48.0 with SOURCE_DATE_EPOCH=1798502400 python -m pip wheel --no-deps --no-build-isolation --no-index .

## Decision

Proceed with a local shadow pilot when representative data is available. Prioritize matching outcomes, reviewing changed decisions and measuring full transaction cost. Keep external authorization, durable workflow execution and business approval in the host application. Full FEEL conformance, multi-user governance, independently observed usability and performance on real customer policies are unverified.
