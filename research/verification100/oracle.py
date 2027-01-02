"""Finite predictions without Decisionroom imports or rule parsing."""

from itertools import product

type Point = tuple[int, bool]
type Values = tuple[int | str, ...]
type Spec = tuple[str, str, Values, int, str, tuple[str, str, str]]
SPECS: tuple[Spec, ...] = (
    ("maintenance", "repairs", (0, 1, 2), 2, "urgent", ("repair", "inspect", "wait")),
    ("procurement", "bids", (0, 1, 2, 3), 2, "high", ("approve", "review", "reject")),
    ("priority", "rank", (1, 2, 3), 1, "override", ("top", "middle", "low")),
    ("missing", "score", (3, 4, 5, 6), 3, "known", ("yes", "ask", "no")),
    ("decimal", "cost", ("749.99", "750.00", "750.01"), 1, "rush", ("audit", "rush", "pass")),
    (
        "date",
        "due",
        ("2028-02-28", "2028-02-29", "2028-03-01"),
        1,
        "late",
        ("new", "late", "old"),
    ),
    ("locked", "level", (2, 3, 4), 2, "fixed", ("open", "hold", "shut")),
    ("weighted", "units", (0, 1, 2, 3), 2, "fast", ("ship", "expedite", "queue")),
    ("tied", "points", (5, 6, 7), 1, "bonus", ("win", "win", "lose")),
    ("version", "revision", (7, 8, 9), 2, "signed", ("current", "signed", "prior")),
)


def points(s: Spec) -> list[Point]:
    return list(product(range(len(s[2])), (False, True)))


def predict(s: Spec, p: Point, swap: bool = False) -> str:
    i, flag = p
    a, b, c = s[5]
    if flag and swap:
        return b
    return a if i >= s[3] else b if flag else c


def hits(s: Spec, p: Point) -> list[str]:
    return (
        (["cut"] if p[0] >= s[3] else [])
        + (["flag"] if p[1] else [])
        + (["copy"] if p[0] >= s[3] else [])
        + ["base"]
    )


def nearest(s: Spec, start: Point, weight: int) -> list[tuple[int, Point]]:
    i, flag = start
    ranked = sorted(
        (abs(j - i) + weight * int(flag != f), (j, f))
        for j, f in points(s)
        if predict(s, (j, f)) == s[5][0] and (s[0] != "locked" or flag == f)
    )
    return [pair for pair in ranked if pair[0] == ranked[0][0]]
