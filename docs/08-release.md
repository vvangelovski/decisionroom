# Deploy a correction and recover

A procurement team changes the finance threshold by one cent. Rehearse the release with an in-memory SQLite registry and a controllable UTC clock. A file path instead of :memory: keeps events across restarts.

## Start with a reviewed baseline

```python
from datetime import UTC, date, datetime, timedelta
from decisionroom import Matrix
from decisionroom.examples import example, cases
from decisionroom.registry import Registry
from decisionroom.release import coverage_at_least, mutation_score_at_least, no_new_conflicts

now = datetime(2026, 1, 2, tzinfo=UTC)
store = Registry(":memory:", reviewers=["lee"], operators=["sam"], clock=lambda: now)
domain = "procurement"
live = Matrix(example(domain))
first = store.propose(live)
first.submit("ana", "Establish baseline")
store.approve(domain, 3, "lee", "Checked routing")
first.activate("sam", "Begin pilot")
day = date(2026, 1, 1)
store.schedule(domain, 3, "sam", "January rules", start=day)
original_cutoff = now
```

Activation controls the current version. Scheduling controls date-based resolution independently. An approved table can be scheduled before activation. Supply authenticated actor IDs from the host application. The registry trusts those IDs. SQLite triggers guard against accidental edits by normal clients. Protect the file and its backups separately.

## Verify the intent and observe impact

```python
draft = live.document
draft["version"] = 4
draft["rules"][2]["when"][0][2] = "2000.01"
release = store.propose(Matrix(draft), baseline=live).require(
    no_new_conflicts(), coverage_at_least(1), mutation_score_at_least(0.95)
)
order = dict(high=False, bids=2, amount="2000.00", due="2026-01-01", supplier="approved")
expectations = [(order, "manager")]
assert release.verify(expectations)["ok"]
assert len(release.shadow(cases(domain))) == 16
now += timedelta(days=1)
release.submit("ana", "Correct threshold", tests=expectations)
store.approve(domain, 4, "lee", "Reviewed all 16 changes")
assert release.canary("account-7", order, 0).value == "finance"
assert release.canary("account-7", order, 100).value == "manager"
```

Publish rejects gaps and conflicting unique rows. The coverage gate measures selected rows. Mutation scoring excludes equivalent mutants and fails the gate when no score exists. Generated tests learn from the policy. Independent business expectations catch a wrong policy that is internally consistent. Gates and supplied cases live on the Release object. The lower-level Registry API can activate an approved version directly. Enforce use of the release path in the host and retain the review evidence there.

For a partial rollout, pass an integer percent and a stable, non-sensitive string. The same domain, version and subject map to a repeatable CRC32 bucket. This is for sampling only. Each call reruns the gates and reads approvals. Keep this pilot path away from high-volume routing.

## Reconstruct what was known

```python
release.activate("sam", "Pilot accepted")
store.schedule(
    domain,
    4,
    "sam",
    "Retroactive correction",
    start=day,
    end=day + timedelta(days=31),
    replace=True,
)
old = store.simulate(domain, [(day, order)], known_at=original_cutoff)
new = store.simulate(domain, [(day, order)], known_at=now)
assert (old[0].value, new[0].value) == ("finance", "manager")
assert store.resolve(domain, effective_on=date(2026, 2, 1)).document["version"] == 3
```

Use a business date for effective_on and a timezone-aware datetime for known_at. Convert source timestamps to your business timezone before taking the date. The interval includes its start and excludes its end. Replacement overlays the old schedule. The last matching event recorded by the cutoff wins. Use an ordered clock. Identical instants cannot distinguish individual writes.

## Roll back both paths

```python
now += timedelta(days=1)
store.activate(domain, 3, "sam", "Return to baseline", expected=4, rollback=True)
store.retire(domain, 4, "sam", "Withdraw January correction")
assert store.current(domain) == 3
assert store.simulate(domain, [(day, order)])[0].value == "finance"
assert (
    store.simulate(domain, [(day, order)], known_at=now - timedelta(days=1))[0].value
    == "manager"
)
store.close()
```

| Symptom | Recovery |
|---|---|
| Stale baseline | Reload the active policy, review the new difference and issue a higher version if the proposal changed |
| Missing approval | Check quorum, author identity and current reviewer membership |
| Unexpected historical route | Inspect both dates and schedule events. Retirement hides that version from all effective dates at later cutoffs |
| No schedule | Handle LookupError explicitly. Falling back silently to the active version can misstate history |
| Interrupted rollout | Reopen the file and read current and history. Activation, scheduling and retirement use separate transactions. Reconcile each before retrying |

The business calendar skips Saturdays, Sundays and supplied holiday dates. A zero-day shift preserves the start. Use it for deadlines. It has no intraday business hours or regional holiday database.

## Upgrading registry callers

Pass the exact nonblank string domain, even for a name such as "1". Use a positive integer for expected, or None when no version is active. Supply Python booleans for rollback and replace. Parse configuration and form inputs explicitly before calling the registry. In Python even the string "false" is truthy. Malformed controls now raise ValueError without recording an event.

No database migration is needed. Review earlier rollback and schedule events against the intended changes if a caller previously passed strings or numeric flags. Existing events remain unchanged.

Release.submit snapshots each supplied case using the candidate's canonical wire facts. Reusing or editing the caller's record after submission leaves the activation checks unchanged. To test changed facts, call verify with the new cases explicitly. Keep the Release object for activation and retain the original review materials separately.

## What a perfect mutation score covers

A score of 1.0 means every non-equivalent mutation generated by this suite was detected. The generator tries row deletions and specific condition edits. Changing an inclusive comparison to equality can escape those tests even with complete selected-row coverage. Check the actual draft with diff and include independent business cases for the changed region.

```python
from decisionroom import Matrix

base = Matrix(
    {
        "domain": "sample",
        "version": 1,
        "mode": "first",
        "fields": {k: {"type": "integer", "min": 0, "max": 2} for k in ("x", "y")},
        "rules": [
            {"name": "both", "when": [["x", ">=", 1], ["y", ">=", 1]], "then": 1},
            {"name": "fallback", "when": [], "then": 0},
        ],
    }
)
suite = base.generate_tests().strengthen()
assert suite.mutations()["score"] == 1.0
draft = base.document
draft["version"] = 2
draft["rules"][0]["when"][1][1] = "=="
edited = Matrix(draft)
assert edited.verify_cases(suite.cases) == []
assert base.diff(edited).changed == 2
business = [({"x": x, "y": 2}, 1) for x in (1, 2)]
assert not base.verify_cases(business)
assert len(edited.verify_cases(business)) == 2
```

## Audit additional single edits

The default Suite methods, CLI and release gates retain their original operators, labels and scores. For a broader review, run the opt-in extended-v1 audit against the cases you actually plan to keep. Continuing the example above:

```python
from decisionroom.testing import audit_mutations, extended_mutants

before = audit_mutations(suite, strengthen=True)
assert before["generated"] == before["denominator"] == 21
assert before["score"] == 19 / 21
assert {s["mutation"] for s in before["survived"]} == {"operator 0.0 ==", "operator 0.1 =="}
assert audit_mutations(suite)["score"] == 1.0
assert edited.verify_cases(suite.cases)
```

With strengthen=True the returned report describes the original cases. After a successful audit the suite also contains a distinguishing case for each survivor, deduplicated by facts and expected result. The answers come from the original table. Keep independently checked business expectations alongside them. To gate on existing tests, score before strengthening and treat a missing score or an exhausted audit as inconclusive.

extended_mutants(policy) yields labelled edits in row order. Indices start at zero. Each edit starts from the original document.

- Delete each row if at least one remains. Remove each individual predicate.
- Replace a scalar comparison with each other legal comparison among ==, !=, <, <=, > and >=. Boolean and category fields allow only == and !=. Invert Boolean literals, including each Boolean list as a whole. For membership lists with multiple entries, also delete one entry at a time.
- Move each ordered scalar literal one legal unit up and down within the domain. Units are integers, days or the smallest declared decimal increment.
- Increment an integer output or append ! to a string. The label is default for unconditional rows and output otherwise. Swap adjacent rows to challenge precedence and collection order.

The unit of counting is a labelled edit. Distinct edits can have the same behavior. A wrong value, gap or UNIQUE overlap on a valid case kills an edit. For remaining edits diff either proves outcome equivalence over the declared domain or supplies a survivor witness. Generated equals killed plus survived plus equivalent. The denominator is killed plus survived. Score is killed divided by that denominator, or None when it is zero.

By default the audit permits 256 edits and 50,000 symbolic states per required comparison. Set positive integer limit and state_limit explicitly to change those bounds. A budget failure raises ValueError without adding cases or returning a partial score. These limits do not bound case count or total execution time. The iterator can yield a prefix before raising. Invalid original cases are rejected. This profile does not exhaust arbitrary replacements, combined edits or all possible reorderings.
