"""Small integer FIRST tables, independent of production code."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from itertools import combinations, product
from math import prod
from operator import eq, ge, gt, le

type Point = tuple[int, ...]
type Space = tuple[Point, ...]
type Term = tuple[int, str, int]
type Terms = tuple[Term, ...]
type Output = int | None
type Values = tuple[Output, ...]


class Exhausted(Exception):
    """No conclusion, even when some candidates were seen."""


def domain(*sizes: int) -> Space:
    if not sizes or any(s < 1 for s in sizes) or prod(sizes) > 64:
        raise Exhausted("domain outside 1..64")
    return tuple(product(*(range(n) for n in sizes)))


def subsets[T](items: tuple[T, ...]) -> Iterator[tuple[T, ...]]:
    for n in range(len(items) + 1):
        yield from combinations(items, n)


def matches(terms: Terms, p: Point) -> bool:
    return all({"==": eq, ">=": ge, "<=": le, ">": gt}[op](p[i], v) for i, op, v in terms)


@dataclass(frozen=True)
class Row:
    name: str
    terms: Terms
    value: int


type Policy = tuple[Row, ...]


def values(rows: Policy, space: Space) -> Values:
    return tuple(next((r.value for r in rows if matches(r.terms, p)), None) for p in space)


def size(rows: Policy) -> tuple[int, int]:
    return len(rows), sum(len(r.terms) for r in rows)


def minimum(rows: Policy, space: Space, limit: int = 256) -> list[Policy]:
    """Each row is absent or present with any subset of its original tests."""
    if len(rows) > 8 or any(len(r.terms) > 8 for r in rows):
        raise Exhausted("shape")
    count = prod(1 + 2 ** len(r.terms) for r in rows) - 1
    if count > min(limit, 4096):
        raise Exhausted(f"need {count} candidates")
    gold = values(rows, space)
    options = [[None, *(replace(r, terms=t) for t in subsets(r.terms))] for r in rows]
    valid: set[Policy] = set()
    for chosen in product(*options):
        candidate = tuple(r for r in chosen if r is not None)
        if candidate and values(candidate, space) == gold:
            valid.add(candidate)
    best = min(map(size, valid))
    return sorted((r for r in valid if size(r) == best), key=repr)


def redundant(rows: Policy, space: Space) -> list[tuple[str, int]]:
    gold = values(rows, space)
    return [
        (r.name, j)
        for i, r in enumerate(rows)
        for j in range(len(r.terms))
        if values(
            (*rows[:i], replace(r, terms=r.terms[:j] + r.terms[j + 1 :]), *rows[i + 1 :]), space
        )
        == gold
    ]


def contradictions(terms: Terms, space: Space) -> list[Terms]:
    """All inclusion-minimal unsatisfiable conjunctions."""
    if len(terms) > 8:
        raise Exhausted("too many tests")
    cores: list[Terms] = []
    for t in subsets(terms):
        if not any(set(c) <= set(t) for c in cores) and not any(matches(t, p) for p in space):
            cores.append(t)
    return cores


def overlaps(rows: Policy, space: Space) -> dict[tuple[str, str], Point]:
    pairs = {}
    for a, b in combinations(rows, 2):
        for p in space:
            if matches(a.terms + b.terms, p):
                pairs[a.name, b.name] = p
                break
    return pairs


def boundaries(space: Space, out: Values) -> list[tuple[int, Point, Point]]:
    lookup = dict(zip(space, out, strict=True))
    edges = []
    for p in space:
        for i, v in enumerate(p):
            q = (*p[:i], v + 1, *p[i + 1 :])
            if q in lookup and lookup[p] != lookup[q]:
                edges.append((i, p, q))
    return edges


def edits(
    space: Space,
    out: Values,
    start: Point,
    target: int,
    locked: tuple[int, ...] = (),
    *,
    distance_first: bool = False,
    limit: int = 64,
) -> list[Point]:
    if len(space) > limit:
        raise Exhausted("incomplete destination scan")
    if start not in space or not set(locked) <= set(range(len(start))):
        raise ValueError("invalid origin or lock")

    def score(p: Point) -> tuple[int, int, Point]:
        changes = [abs(x - y) for x, y in zip(p, start, strict=True)]
        n, d = sum(map(bool, changes)), sum(changes)
        return (d, n, p) if distance_first else (n, d, p)

    return sorted(
        (
            p
            for p, v in zip(space, out, strict=True)
            if v == target and all(start[i] == p[i] for i in locked)
        ),
        key=score,
    )


def delta(space: Space, before: Values, after: Values) -> list[tuple[Point, Output, Output]]:
    return [(p, a, b) for p, a, b in zip(space, before, after, strict=True) if a != b]


def retune(
    rows: Policy,
    space: Space,
    point: Point,
    target: int,
    downstream: Callable[[Point, Output], Output],
    limit: int = 256,
) -> list[tuple[Policy, Space]]:
    """Replace thresholds with domain values. Minimize replacements then collateral effects."""
    if point not in space:
        raise ValueError("outside domain")
    slots = [
        (i, j, axis, v) for i, r in enumerate(rows) for j, (axis, _, v) in enumerate(r.terms)
    ]
    options = [sorted({p[axis] for p in space}) for _, _, axis, _ in slots]
    if prod(map(len, options)) > min(limit, 4096):
        raise Exhausted("threshold product")

    def final(policy: Policy) -> Values:
        return tuple(
            downstream(p, v) for p, v in zip(space, values(policy, space), strict=True)
        )

    gold = final(rows)
    wins: list[tuple[Policy, Space]] = []
    best = (len(slots) + 1, len(space) + 1)
    for choice in product(*options):
        changes = {(i, j): n for (i, j, _, v), n in zip(slots, choice, strict=True) if n != v}
        candidate = tuple(
            replace(
                r,
                terms=tuple(
                    (a, op, changes.get((i, j), v)) for j, (a, op, v) in enumerate(r.terms)
                ),
            )
            for i, r in enumerate(rows)
        )
        result = final(candidate)
        if result[space.index(point)] != target:
            continue
        spill = tuple(p for p, _, _ in delta(space, gold, result) if p != point)
        score = len(changes), len(spill)
        if score < best:
            best = score
            wins = []
        if score == best:
            wins.append((candidate, spill))
    return wins


def dependencies(space: Space, out: Values) -> dict[int, tuple[Point, Point]]:
    """One distinguishing adjacent pair per influential axis."""
    witnesses: dict[int, tuple[Point, Point]] = {}
    for axis, p, q in boundaries(space, out):
        witnesses.setdefault(axis, (p, q))
    return witnesses


def summary(
    label: str, names: tuple[str, ...], space: Space, before: Values, after: Values
) -> str:
    changes = delta(space, before, after)
    lines = [f"{label} changed on {len(changes)} of {len(space)} inputs."]
    for p, a, b in changes:
        where = ", ".join(f"{key}={value}" for key, value in zip(names, p, strict=True))
        lines.append(f"  {where}  {a} → {b}")
    return "\n".join(lines)
