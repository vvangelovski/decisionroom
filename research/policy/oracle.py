"""Brute-force reference using business conditions and ordered finite lists only."""

from dataclasses import dataclass
from itertools import combinations, product
from math import prod

type Facts = dict[str, object]
type Axes = dict[str, tuple[object, ...]]
type Value = str | int


@dataclass(frozen=True)
class Problem:
    name: str
    axes: Axes
    targets: tuple[Value, ...]
    lock: str
    directional: str

    def points(self) -> list[Facts]:
        keys = sorted(self.axes)
        if prod(len(v) for v in self.axes.values()) > 32 or len(keys) > 5:
            raise ValueError("outside reference budget")
        return [
            dict(zip(keys, row, strict=True)) for row in product(*(self.axes[k] for k in keys))
        ]

    def answer(self, p: Facts) -> Value:
        if self.name == "maintenance":
            if p["urgent"] or (p["asset"] == "press" and p["repairs"] == 2):
                return "safety"
            return (
                "quality"
                if p["cost"] == "750.00" or p["inspection"] == "2025-12-31"
                else "manager"
            )
        if self.name == "procurement":
            if p["high"] or (p["supplier"] == "new" and p["bids"] == 1):
                return "director"
            return (
                "finance" if p["amount"] == "2000.00" or p["due"] == "2025-12-31" else "manager"
            )
        if self.name != "synthetic":
            raise ValueError("unsupported")
        return int(p["x"] == 3 or p["y"] == p["z"] == 1)

    def coordinates(self, p: Facts) -> tuple[int, ...]:
        return tuple(self.axes[k].index(p[k]) for k in sorted(self.axes))


dates = ("2025-12-31", "2026-01-01")
flags = (False, True)
problems = (
    Problem(
        "maintenance",
        {
            "urgent": flags,
            "repairs": (1, 2),
            "asset": ("press", "pump"),
            "cost": ("749.99", "750.00"),
            "inspection": dates,
        },
        ("safety", "quality", "manager"),
        "urgent",
        "cost",
    ),
    Problem(
        "procurement",
        {
            "high": flags,
            "bids": (1, 2),
            "supplier": ("new", "approved"),
            "amount": ("1999.99", "2000.00"),
            "due": dates,
        },
        ("director", "finance", "manager"),
        "high",
        "bids",
    ),
    Problem(
        "synthetic", {k: tuple(range(4 if k == "x" else 2)) for k in "wxyz"}, (0, 1), "y", "x"
    ),
)


@dataclass(frozen=True, order=True)
class Rank:
    cost: int
    count: int
    coords: tuple[int, ...]


def rank(
    problem: Problem,
    space: list[Facts],
    start: Facts,
    target: object,
    locks: tuple[str, ...],
    weights: dict[str, int],
    directions: dict[str, str],
) -> list[Rank]:
    result = []
    origin = problem.coordinates(start)
    for p in space:
        y = problem.answer(p)
        if type(y) is not type(target) or y != target:
            continue
        coords = problem.coordinates(p)
        steps = {k: coords[i] - origin[i] for i, k in enumerate(sorted(p))}
        if any(steps[k] for k in locks):
            continue
        if any(steps[k] * (1 if d == "increase" else -1) < 0 for k, d in directions.items()):
            continue
        # Nominal and Boolean fields have exactly two options, hence unit distance.
        cost = sum(abs(v) * weights.get(k, 1) for k, v in steps.items())
        result.append(Rank(cost, sum(v != 0 for v in steps.values()), coords))
    return sorted(result)


def smallest(problem: Problem, space: list[Facts], start: Facts) -> Facts:
    # Each retained subset must separate the origin from every differently routed point.
    differences = [
        {k for k in p if p[k] != start[k]}
        for p in space
        if problem.answer(p) != problem.answer(start)
    ]
    for size in range(len(start) + 1):
        for subset in combinations(sorted(start), size):
            if all(diff.intersection(subset) for diff in differences):
                return {k: start[k] for k in subset}
    raise AssertionError("even full assignment failed")
