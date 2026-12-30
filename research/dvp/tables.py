"""Small deletion proofs and exhaustive version comparisons."""

from collections import Counter
from dataclasses import dataclass
from itertools import product
from math import prod

from research.policy.exact import (
    Key,
    Plan,
    Point,
    Search,
    Table,
    apply,
    cost,
    minimize,
    observe,
    points,
)

type Trace = tuple[Key, tuple[str, ...], tuple[str, ...]]
type Event = tuple[Point, Trace, Trace, str]


def validate(t: Table) -> None:
    if (
        minimize(t, 0).status == "unsupported"
        or len(t.axes) > 6
        or len(t.rows) > 6
        or any(len(r.tests) > 6 for r in t.rows)
        or prod(n for _, n in t.axes) > 32
    ):
        raise ValueError("outside bounded integer grammar")


def reference(t: Table, p: Point) -> Trace:
    hits = []
    for row in t.rows:
        for i, op, n in row.tests:
            relation = (p[i] > n) - (p[i] < n)
            if (
                relation
                not in {
                    "==": [0],
                    "!=": [-1, 1],
                    "<": [-1],
                    "<=": [-1, 0],
                    ">": [1],
                    ">=": [0, 1],
                }[op]
            ):
                break
        else:
            hits.append(row)
    ids = tuple(r.name for r in hits)
    if not hits or t.mode == "unique" and len(hits) > 1:
        return ("overlap" if hits else "gap", None), ids, ()
    v = hits[0].result
    return ("str" if isinstance(v, str) else "int", v), ids, (ids[0],)


def _plans(t: Table) -> list[Plan]:
    options = []
    for r in t.rows:
        options.append(
            [
                None,
                *[
                    tuple(j for j in range(len(r.tests)) if mask >> j & 1)
                    for mask in range(1 << len(r.tests))
                ],
            ]
        )
    return [
        tuple((i, s) for i, s in enumerate(c) if s is not None)
        for c in product(*options)
        if any(s is not None for s in c)
    ]


def optimize(t: Table, budget: int = 4096, audit: bool = False) -> Search:
    validate(t)
    bound = minimize(t, 0).candidates
    assert bound is not None
    if type(budget) is not int or budget < 0:
        raise ValueError("budget")
    if bound > min(budget, 4096) or sum(1 + len(r.tests) for r in t.rows) > 12:
        return Search("inconclusive", bound)
    if not audit:
        return minimize(t, budget)
    space = points(t)
    original = [observe(t, p) for p in space]
    ordered = sorted(_plans(t), key=lambda q: (cost(q), q))
    winners: list[Plan] = []
    for q in ordered:
        if winners and cost(q) > cost(winners[0]):
            break
        other = apply(t, q)
        if all(observe(other, p) == x for p, x in zip(space, original, strict=True)):
            winners.append(q)
    return Search("optimal", bound, tuple(winners))


def certify(t: Table, s: Search, audit: bool = False, budget: int = 4096) -> bool:
    validate(t)
    width = sum(1 + len(r.tests) for r in t.rows)
    count = prod(1 + 2 ** len(r.tests) for r in t.rows) - 1
    if (
        type(budget) is not int
        or width > 12
        or count > min(budget, 4096)
        or s.status != "optimal"
    ):
        return False
    space = list(product(*(range(n) for _, n in t.axes)))
    gold = [reference(t, p) for p in space]
    valid = []
    for mask in range(1, 2**width):
        offset = 0
        kept = []
        for i, row in enumerate(t.rows):
            js = tuple(j for j in range(len(row.tests)) if mask & (2 << (offset + j)))
            if mask & (1 << offset):
                kept.append((i, js))
            elif js:
                break
            offset += 1 + len(row.tests)
        else:
            from research.policy.exact import Row

            other = Table(
                t.domain,
                t.axes,
                t.mode,
                tuple(
                    Row(t.rows[i].name, tuple(t.rows[i].tests[j] for j in js), t.rows[i].result)
                    for i, js in kept
                ),
            )
            actual = [reference(other, p) for p in space]
            if all(
                a == b if audit else a[0] == b[0] for a, b in zip(actual, gold, strict=True)
            ):
                valid.append(((len(kept), mask.bit_count() - len(kept)), tuple(kept)))
    best = min(valid)[0]
    return repr(s) == repr(
        Search("optimal", count, tuple(sorted(q for score, q in valid if score == best)))
    )


@dataclass(frozen=True)
class Proof:
    status: str
    audit: bool
    events: tuple[Event, ...] = ()

    def explanations(self) -> tuple[str, ...]:
        def describe(t: Trace) -> str:
            return f"{t[0]!r}, selected {t[2]!r}, matches {t[1]!r}"

        return tuple(
            f"{point} {kind}: {describe(x)} -> {describe(y)}"
            for point, x, y, kind in self.events
            if x != y
        )

    def summary(self) -> dict[str, int]:
        return dict(Counter(e[3] for e in self.events))

    def witness(self) -> Event | None:
        return next(
            (e for e in self.events if e[3] == "outcome" or self.audit and e[3] == "trace"),
            None,
        )


def align(a: Table, b: Table) -> Table:
    validate(a)
    validate(b)
    if a.domain != b.domain or a.mode != b.mode or dict(a.axes) != dict(b.axes):
        raise ValueError("schema")
    from dataclasses import replace

    mapping = [a.axes.index(axis) for axis in b.axes]
    return replace(
        b,
        axes=a.axes,
        rows=tuple(
            replace(r, tests=tuple((mapping[i], op, v) for i, op, v in r.tests)) for r in b.rows
        ),
    )


def compare(a: Table, b: Table, budget: int = 32, audit: bool = False) -> Proof:
    aligned = align(a, b)
    if type(budget) is not int or budget < 0:
        raise ValueError("budget")
    if len(points(a)) > budget:
        return Proof("inconclusive", audit)
    events = []
    for p in points(a):
        left, r = observe(a, p), observe(aligned, p)
        events.append(
            (p, left, r, "outcome" if left[0] != r[0] else "trace" if left != r else "same")
        )
    proof = Proof("equivalent", audit, tuple(events))
    return Proof("different", audit, proof.events) if proof.witness() else proof


def replay(a: Table, b: Table, s: Proof, audit: bool = False, budget: int = 32) -> bool:
    validate(a)
    validate(b)
    if (a.domain, a.mode, sorted(a.axes)) != (b.domain, b.mode, sorted(b.axes)):
        return False
    if type(budget) is not int or prod(n for _, n in a.axes) > budget:
        return False
    rows = []
    different = False
    for p in product(*(range(n) for _, n in a.axes)):
        facts = dict(zip(a.axes, p, strict=True))
        x = reference(a, p)
        y = reference(b, tuple(facts[k] for k in b.axes))
        kind = "same" if x == y else "trace" if x[0] == y[0] else "outcome"
        different |= x != y if audit else x[0] != y[0]
        rows.append((p, x, y, kind))
    return len(rows) <= budget and repr(s) == repr(
        Proof("different" if different else "equivalent", audit, tuple(rows))
    )
