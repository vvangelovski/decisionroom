# M40 offline verification

Local public baseline f134de26568197cec93bc0ad3e6469d1fb784a0c names 27bbe10fc3c8d7d9431c62fef1509f43c8b03aa3 in its subject. The original object was unavailable for independent tree comparison. No source or gate changes. See PLAN.md and freeze 197d895.

## Results and scope

Ten JSON shards under manifest/ form one ordered per-ID manifest. Checkpoint n covers IDs 10n−9 through 10n. Each record links policy and claim to PLAN.md position and oracle.SPECS by block, with inline evidence at seed 17 and seed22, control, status, bounds and blockers. A record is emitted only after its comparisons pass. All 100 passed both seeds and replay. Each checkpoint has nine API trials and one API plus model minimum. Zero blocked smoke trials. No third-party peer tested. All extended trials deferred.

These are ten synthetic Matrix policies sharing one predicate structure. Maintenance and procurement use reduced repairs/urgent and bids/high decisions, not the full example documents. Priority means first hit. Missing facts use omission for partial evaluation and full completions for properties requiring complete facts. Date windows use adjacent days around leap day. Locks and weights constrain alternatives only. Ties mean equal output, with separate attribution. Version drift changes only the pinned version. Seeds change version and batch rotation, not statistical coverage.

Enumeration covers six or eight points. Row bits from low to high denote cut, flag, copy and base. A subset keeps order. Empty denotes a gap in the model because Matrix requires a row. All 15 other subsets use Matrix.diff checked against independent enumeration. Masks 11 and 15 always work, 14 additionally works for tied outputs. Minimum three preserves values only. Least witness uses ascending wire index then false before true. Recourse costs count adjacent units and boolean flips. See tie086.json and the PLAN amendment for the corrected verifier prediction. No production inference.

## Repeat from this directory

Use Python 3.12+ with the checkout on the import path. Only development checks need optional tools.

```sh
export PYTHONPATH=/work PYTHONDONTWRITEBYTECODE=1 RAYON_NUM_THREADS=1
timeout 15s python -S campaign.py
timeout 15s python -S campaign.py --replay
timeout 15s python -S audit.py
timeout 15s python -S -m unittest test_smoke
timeout 15s ruff check .
timeout 15s ruff format --check .
timeout 15s mypy --strict --cache-dir=/dev/null --follow-imports=silent .
```

Default resumes one missing ten-ID checkpoint, doing no new work on complete evidence. Replay recomputes every requested checkpoint in a fresh invocation and compares canonical bytes. The independent audit checks smoke IDs, compiled rotations, four predicate regions for every subset, disagreement counts and versions using saved data. Digest checks detect accidental damage only. Require contiguous complete evidence, successful replay, resolved failures, and smoke audit before accepting results. A zero exit on resume alone is insufficient.

## Deferred operation

Only after separate supervisor confirmation of M409 PASS, benchmark reservations and allowance, in a cleared window, example commands are

```sh
python -S campaign.py --rounds 20 --cleared --limit 1
python -S campaign.py --rounds 20 --cleared --replay
```

Repeat the first command manually to complete 200 checkpoints in extended/ before the second. Clearance is an operator attestation. Never run during quiet or outside the approved resource/time budget. Stop immediately on contention, external 30% weekly guard, lost clearance, timeout, invalid data or mismatch. No automatic retries or resumption. Replay ignores limit and needs a separately adequate window. Extended execution is untested. Rounds 2–100 use seeds 101–199 to shift wire values and cycle cut indices except weighted, after the two-seed first round. This scales case count within the same shapes.

One writer only. Each file is capped at 32 KiB, at most 1000 extended shards plus temporary and failure files, under 32 MiB of payload excluding smoke, repository history and filesystem overhead. Atomic replacement protects completed checkpoints from ordinary interruption, without power-loss durability guarantees. Interrupt with Ctrl-C. Reissue the same command only after review and clearance. A failure.json blocks progress until explicitly acknowledged with --retry. Preserve and investigate it first, as another failure can replace it. Archive resolved markers separately. Restore damaged evidence from a trusted checkpoint before replay. Never merge partial results across revisions.
