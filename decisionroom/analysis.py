"""Bounded symbolic reasoning over finite, ordered fact domains."""

from bisect import bisect_right
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from math import prod
from typing import TYPE_CHECKING

from .compat import MISSING
from .matrix import Matrix, PathCost, Record, Result, _same_result, require

if TYPE_CHECKING:
    type _Outcomes = frozenset[Result]
    type _Regions = tuple[Record, ...]
else:
    _Outcomes = frozenset
    _Regions = tuple

type Counts = dict[tuple[int, int], tuple[int, tuple[int, ...]]]


@dataclass(frozen=True)
class Partial:
    possible_outcomes: _Outcomes
    required_facts: tuple[str, ...]

    @property
    def next_question(self):  # type: () -> str | None
        return next(iter(self.required_facts), None)

    @property
    def value(self):  # type: () -> object
        return (
            next(iter(self.possible_outcomes)) if len(self.possible_outcomes) == 1 else MISSING
        )


def suffix(m: Matrix) -> list[int]:
    remaining = [m._full]
    for _, _, _, masks in reversed(m._index):
        fixed = remaining[-1]
        for mask in masks:
            fixed &= mask
        remaining.append(fixed)
    return remaining[::-1]


def prune(m: Matrix, active: int, rest: int) -> int:
    certain = active & rest
    if m._mode == "first" and certain:
        return active & (((certain & -certain) << 1) - 1)
    return active


def partial(m: Matrix, facts: Mapping[str, object], limit: int) -> Partial:
    require(set(facts) <= m._fields.keys(), "Unknown facts")
    fixed = m._full
    for k, f, edges, masks in m._index:
        if facts.get(k, MISSING) is not MISSING:
            fixed &= masks[bisect_right(edges, f.encode(facts[k])) - 1]
    rest = suffix(m)
    nodes: dict[tuple[object, ...], int] = {}
    needed: set[str] = set()
    outputs: set[Result] = set()
    visits = 0
    work = 0

    @cache
    def visit(i: int, mask: int) -> int:
        nonlocal visits, work
        visits += 1
        require(visits <= limit, "Partial decision budget exceeded")
        key: tuple[object, ...]
        if i == len(m._index):
            v = m._value(mask)
            outputs.add(v)
            key = ("value", v)
        else:
            k, _, _, masks = m._index[i]
            options = [mask] if facts.get(k, MISSING) is not MISSING else dict.fromkeys(masks)
            work += len(options)
            require(work <= 5000000, "Partial transition budget exceeded")
            children = tuple(visit(i + 1, prune(m, mask & v, rest[i + 1])) for v in options)
            if len(set(children)) == 1:
                return children[0]
            needed.add(k)
            key = (i, children)
        return nodes.setdefault(key, len(nodes))

    visit(0, fixed)
    return Partial(frozenset(outputs), tuple(k for k in m._fields if k in needed))


def outcome(m: Matrix, mask: int) -> tuple[str, Result | None]:
    if not mask:
        return "gap", None
    if m._mode == "unique" and mask.bit_count() != 1:
        return "overlap", None
    return "ok", m._value(mask)


@dataclass(frozen=True)
class Difference:
    total: int
    changed: int
    regions: _Regions
    states: int

    @property
    def equivalent(self):  # type: () -> bool
        return self.changed == 0

    def prove_equivalent(self):  # type: () -> bool
        require(self.equivalent, f"Different outcomes at {self.counterexamples[:1]}")
        return True

    @property
    def new_conflicts(self):  # type: () -> tuple[Record, ...]
        return tuple(
            r
            for r in self.regions
            if r["after"][0] == "overlap" and r["before"][0] != "overlap"
        )

    @property
    def counterexamples(self):  # type: () -> tuple[Record, ...]
        return tuple(r["witness"] for r in self.regions)


def difference(a: Matrix, b: Matrix, limit: int) -> Difference:
    require(a._fields == b._fields, "Incompatible schemas")
    left, right = suffix(a), suffix(b)
    states: Counts = {(a._full, b._full): (1, ())}
    visits = 1
    work = 0
    for i, ((_, f, edges, masks), (_, _, other, values)) in enumerate(
        zip(a._index, b._index, strict=True), 1
    ):
        cuts = sorted(set(edges) | set(other) | {f.high + 1})
        nxt: Counts = {}
        work += len(states) * (len(cuts) - 1)
        require(work <= 5000000, "Comparison work budget exceeded")
        for lo, hi in zip(cuts[:-1], cuts[1:], strict=True):
            am = masks[bisect_right(edges, lo) - 1]
            bm = values[bisect_right(other, lo) - 1]
            for (x, y), (size, path) in states.items():
                pair = prune(a, x & am, left[i]), prune(b, y & bm, right[i])
                n, witness = nxt.get(pair, (0, (*path, lo)))
                nxt[pair] = n + size * (hi - lo), witness
                require(visits + len(nxt) <= limit, "Comparison state budget exceeded")
        states = nxt
        visits += len(states)
    regions: list[Record] = []
    for (x, y), (size, path) in states.items():
        old, new = outcome(a, x), outcome(b, y)
        if old != new:
            regions.append(
                {
                    "before": old,
                    "after": new,
                    "size": size,
                    "witness": a._wire(dict(zip(a._fields, path, strict=True))),
                }
            )
    return Difference(
        prod(f.high - f.low + 1 for f in a._fields.values()),
        sum(r["size"] for r in regions),
        tuple(regions),
        visits,
    )


def alternatives(
    m: Matrix,
    facts: object,
    target: object,
    locked: Iterable[str],
    costs: Mapping[str, int],
    directions: Mapping[str, str],
    count: int,
    limit: int,
) -> list[Record]:
    old = m._encode(facts)
    locked = set(locked)
    require(type(count) is int and 1 <= count <= 50, "Request 1–50 alternatives")
    require(
        (set(locked) | set(costs) | set(directions)) <= m._fields.keys(), "Unknown constraint"
    )
    require(all(type(c) is int and c > 0 for c in costs.values()), "Use positive integer costs")
    require(
        all(
            v in ("increase", "decrease") and m._fields[k].kind not in ("boolean", "category")
            for k, v in directions.items()
        ),
        "Invalid direction",
    )
    rest = suffix(m)
    states: dict[int, list[PathCost]] = {m._full: [(0, 0, ())]}
    visits = 1
    work = 0
    for i, (k, f, edges, masks) in enumerate(m._index):
        nxt: dict[int, list[PathCost]] = {}
        choices = []
        origin = old[k]
        for j, (lo, mask) in enumerate(zip(edges, masks, strict=True)):
            hi = edges[j + 1] - 1 if j + 1 < len(edges) else f.high
            if k in locked or directions.get(k) == "increase":
                lo = max(lo, origin)
            if k in locked or directions.get(k) == "decrease":
                hi = min(hi, origin)
            if lo > hi:
                continue
            pivot = min(max(origin, lo), hi)
            candidates: Iterable[int] = range(
                max(lo, pivot - count + 1), min(hi, pivot + count - 1) + 1
            )
            if f.kind == "category":
                candidates = sorted(set(range(lo, min(lo + count, hi + 1))) | {pivot})
            for n in candidates:
                d = int(n != origin) if f.kind in ("boolean", "category") else abs(n - origin)
                choices.append((mask, costs.get(k, 1) * d, int(n != origin), n))
        work += sum(map(len, states.values())) * len(choices)
        require(work <= 2000000, "Alternative work budget exceeded")
        for current, paths in states.items():
            for mask, cost, delta, n in choices:
                key = prune(m, current & mask, rest[i + 1])
                if not key:
                    continue
                pool = nxt.setdefault(key, [])
                require(visits + len(nxt) <= limit, "Alternative state budget exceeded")
                pool.extend((c + cost, num + delta, (*p, n)) for c, num, p in paths)
                pool.sort()
                del pool[count:]
        states = nxt
        visits += len(states)
    results = []
    before = m._wire(old)
    winners = sorted(
        p
        for mask, paths in states.items()
        if _same_result(outcome(m, mask), ("ok", target))
        for p in paths
    )
    for cost, num, path in winners[:count]:
        x = m._wire(dict(zip(old, path, strict=True)))
        results.append(
            {
                "facts": x,
                "cost": cost,
                "count": num,
                "changed": {k: [before[k], v] for k, v in x.items() if before[k] != v},
                "receipt": m.decide(x).evidence,
            }
        )
    return results
