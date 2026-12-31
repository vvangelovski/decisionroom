"""Finite declarative subset. Facts are valid by construction."""

from dataclasses import dataclass
from itertools import combinations, product
from operator import eq, ge, le

type Facts = dict[str, int]
type Test = tuple[str, str, int]
type Row = tuple[str, tuple[Test, ...], str]
type Rows = tuple[Row, ...]


@dataclass(frozen=True)
class Case:
    domain: str
    a: str
    b: str
    q: str
    routes: str
    pattern: int
    keys: tuple[str, str]

    def space(self) -> list[Facts]:
        return [
            {self.a: a, self.b: b, self.q: q}
            for a, b, q in product((False, True), (False, True), range(3))
        ]

    def rules(self, v: int) -> Rows:
        a = (self.a, "==", True)
        b = (self.b, "==", True)
        high = (self.q, ">=", 3 - v)
        low = (self.q, "<=", v - 1)
        conditions = (
            ((a,), (b, high)),
            ((a, high), (b,)),
            ((a, b), (low,)),
            ((a,), (low,), (b,)),
            ((high,), (a, b)),
        )[self.pattern]
        return tuple(
            (f"r{i}", tests, route)
            for i, (tests, route) in enumerate(
                zip((*conditions, ()), self.routes.split(), strict=True)
            )
        )


# Keys are route indices, grouped by the two flags. Quantity increases left to right.
CASES = (
    Case(
        "maintenance",
        "lockout",
        "vibration",
        "repeat_faults",
        "isolate inspect run",
        0,
        ("222221000000", "222211000000"),
    ),
    Case(
        "procurement",
        "unapproved",
        "overseas",
        "spend_band",
        "block compliance buy",
        1,
        ("222111220110", "222111200100"),
    ),
    Case(
        "inventory",
        "reserved",
        "sole_source",
        "days_left",
        "allocate replenish hold",
        2,
        ("122122122000", "112112112000"),
    ),
    Case(
        "manufacturing",
        "guard_open",
        "sample_due",
        "yield_band",
        "stop rework inspect release",
        3,
        ("133122000000", "113112000000"),
    ),
    Case(
        "logistics",
        "perishable",
        "remote",
        "delay_days",
        "expedite chilled standard",
        4,
        ("220220220110", "200200200100"),
    ),
    Case(
        "hr",
        "visa_pending",
        "relocation",
        "dependents",
        "defer counsel onboard",
        0,
        ("222221000000", "222211000000"),
    ),
    Case(
        "service",
        "repeat_contact",
        "premium",
        "outage_hours",
        "incident priority queue",
        1,
        ("222111220110", "222111200100"),
    ),
    Case(
        "insurance",
        "injury",
        "disputed",
        "evidence_count",
        "specialist request adjust",
        2,
        ("122122122000", "112112112000"),
    ),
    Case(
        "energy",
        "grid_fault",
        "peak",
        "reserve_band",
        "island curtail discharge charge",
        3,
        ("133122000000", "113112000000"),
    ),
    Case(
        "release",
        "migration",
        "friday",
        "failed_checks",
        "block postpone deploy",
        4,
        ("220220220110", "200200200100"),
    ),
)


def failed(row: Row, f: Facts) -> list[str]:
    return [k for k, op, n in row[1] if not {"==": eq, ">=": ge, "<=": le}[op](f[k], n)]


def hits(rows: Rows, f: Facts) -> list[str]:
    return [r[0] for r in rows if not failed(r, f)]


def route(rows: Rows, f: Facts) -> str | None:
    return next((r[2] for r in rows if not failed(r, f)), None)


def certificates(rows: Rows, space: list[Facts], f: Facts) -> list[Facts]:
    return [
        part
        for n in range(len(f) + 1)
        for keys in combinations(sorted(f), n)
        if all(
            route(rows, g) == route(rows, f) for g in space if (all(g[k] == f[k] for k in keys))
        )
        for part in [{k: f[k] for k in keys}]
    ]


def ranked(
    rows: Rows, space: list[Facts], f: Facts, target: str, locked: tuple[str, ...], costs: Facts
) -> list[tuple[int, int, tuple[int, ...]]]:
    return sorted(
        (
            sum(costs.get(k, 1) * abs(g[k] - f[k]) for k in f),
            sum(g[k] != f[k] for k in f),
            tuple(g[k] for k in sorted(f)),
        )
        for g in space
        if route(rows, g) == target and all(f[k] == g[k] for k in locked)
    )
