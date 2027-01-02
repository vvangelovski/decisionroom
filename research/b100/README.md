# B100 preparation at M40

This opt-in lab uses invented data. Its rehearsal collects correctness evidence only. No timing, throughput, competitor support or scaling result follows from preparation. DVP50 was replayed first against both stored transcripts at e4e5bc0. DVP47 remains blocked because pytest is absent.

## Rehearse locally

Use the repository root and the existing Python 3.13 tools environment. No installation or service is required. Run serially inside the guarded container.

```sh
export PATH=/runstate/home/tools/bin:$PATH RUFF_NUM_THREADS=1
PYTHONHASHSEED=11 timeout 30 python -B -m research.b100.prepare >/tmp/b100-a
PYTHONHASHSEED=73 timeout 30 python -B -m research.b100.prepare >/tmp/b100-b
cmp /tmp/b100-a /tmp/b100-b
timeout 15 python -B -m research.b100.campaign normalized maintenance >/tmp/b100-plan
timeout 30 mypy --strict --no-incremental --cache-dir=/tmp/b100-check research/b100
timeout 30 ruff check research/b100
timeout 30 ruff format --check research/b100
```

The report contains test counts, oracle transcript, scenario outcomes, source metrics, mutation counts, environment, local revision and job lists. Verify the envelope by hashing the UTF-8 bytes of json.dumps(report, sort_keys=True) with SHA256. The default campaign CLI emits only unrun records. An absent worker result is never a zero.

## Later campaign contract

Only the external queue may release execution after preparation. In an authorized later session append --execute-approved to the campaign command for one group and domain at a time. Groups are normalized, wire, phases, scale and threads. Domains are maintenance and procurement. Keep separate local JSON outputs. The scale group is domain independent. Run it once. Do not invoke worker directly. The parent starts one fresh child per job with an eight-second timeout. Keep an outer timeout and the external health guard active. Stop after any sign of contention. No retries to hide errors.

The guard requires 50000/100000 CPU quota, 1 GiB memory and zero swap. It refuses 768 MiB or more current usage and recorded high, max or OOM events. This is a pre/post check, not continuous monitoring. The existing cgroup enforces the hard cap. No limits are changed. Only the threads group requests explicit parallelism, with at most four worker threads and one chunk per slot. Native math pools are requested at one. Optional library internal behavior remains unverified. Timeouts, failed parity and blocked core jobs stop further scheduling. Retain stderr and mark an interrupted group incomplete.

### Semantic gates

The two 32-point products come from research.policy.oracle. In each, flag becomes 0/1, repairs or bids stays integer, currency becomes exact cents, day is relative to 2026-01-01, and category is its declared ordinal. The wrapper rejects missing keys, Boolean/integer substitutions and out-of-product inputs. Compare typed FIRST labels only. Earliest flagged review precedes exposure, amount, overdue and fallback. Normalized trials receive five integers. Wire trials include checking and converting original facts. Both exclude model construction and transport I/O. SpiffWorkflow and pyDMNrules receive generated normalized XML. Durable rules use mutually exclusive branches. Never infer native handling of absent values, XML features or explanation support from wrapper parity.

All six optional distributions are currently absent. Five version pins are read from requirements-lab.txt. The ZEN graph is a candidate mapping with locally checked cells. No ZEN pin can be substantiated from this checkout. The adapter requires a separately reviewed local zen-pin.json with distribution zen-engine, exact version, source and record_sha256 of installed RECORD text. Do not auto-trust installed versions. A metadata digest identifies the inventory and does not authenticate the binaries. The proposed binding and other optional calls require independent offline integration before claims. Adapter exceptions are blocked, mismatches incorrect, excluded semantics unsupported, exhausted worker time timed out, and undispatched work unrun. Only successful timed jobs have measured status.

Scale uses exact equality rows, a distinct final uncovered input, or a broad first rule to test precedence. Compare the expected index or absence via a formula separate from row scanning. Covered and gap products differ by one endpoint. Compiled publication rejects gaps. Standard and compiled have a 256-row bound. Large Python-only generation has no equivalent Decisionroom comparator. Scale records are correctness checks only.

Rehearsal reuses DVP and policy tests for constrained alternatives, certificates, audit and mutations. Score is killed divided by killed plus surviving on the exhaustively classified trap. DMN checks cover ordered collection via RULE ORDER and COLLECT SUM separately. XML import requires explicit field bounds. Tests use synthetic inputs and generated XML only.

### Later cost interpretation

Rotate the engine order one position per seed (11, 73, 137). Require parity on every input, then one untimed warmup sweep and three measured sweeps of the same 32 inputs. Retain every batch duration, median and observed range. Only complete nine-sample sets enter summaries. Within-process observations are dependent. No confidence level or population extrapolation is implied. Setup includes adapter construction and any lazy imports. Amortization uses ceiling of 32 times nonnegative extra median setup divided by median batch saving. Null means missing data or no positive saving.

The phases group isolates Decisionroom import after worker plumbing, JSON parse, construction, publication validation, compilation including repeat validation and first compiled decision. Cold standard process includes startup, harness, correctness check and shutdown. Linux peak RSS is a whole-worker high-water mark. Traced Python peak and retained net blocks include snapshot overhead and omit untracked native allocations. Neither estimates per-decision memory.

Thread workloads replay indexed results against serial expectations. Compare shared compiled plans with one plan per chunk. Async uses two executor jobs. Service samples exclude queue delay. Pool size does not establish simultaneous execution. Only request --gil 0 and --gil 1 on the same free-threaded build, comparing matching task, seed, revision, caps and inputs after checking actual mode. No matched build is available here.

### Developer walkthrough

Read cases.document, inspect the normalized Maintenance threshold, and run prepare. In authoring, changing >= to > sends the exact 750.00 fixture from quality to manager. Invalid operator input must yield a validation diagnostic. Compare these observable steps using the same rubric for each future adapter. Record setup commands, pinned direct packages, normalized rule lines, implementation lines, diff, diagnostic, authored fixtures and replay outcome separately. Rule lines use two-space sorted JSON. Adapter and test lines count nonblank non-comment physical lines including shared helpers. They describe this harness, not a per-engine productivity ranking. Leave unsupported comparisons empty. No human effort estimates.

## Execution note

The original two async seed-11 jobs reached the outer timeout. A two-item integer executor probe also stalled in selector wait. The revised worker waits for the same two ordered jobs with up to 20 waits of 50 ms each. This bounds selector sleeps. Service samples still measure only evaluation inside each chunk. Keep original failures and revised runs separate. Never interpret these samples as end-to-end scheduler latency.
