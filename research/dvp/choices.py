"""Finite case-specific certificates, separate from the import-free oracle."""

from dataclasses import dataclass, field
from itertools import combinations
from json import dumps

from decisionroom import Matrix
from decisionroom.matrix import Record
from research.policy.adapter import narrow, synthetic
from research.policy.oracle import Facts, Problem, problems, rank


def model(p: Problem) -> Matrix:
    if p not in problems:
        raise ValueError("unrecognized fixture")
    return synthetic() if p.name == "synthetic" else narrow(p.name, p.axes)


@dataclass(frozen=True)
class Request:
    problem: Problem
    start: Facts
    target: object
    locks: tuple[str, ...] = ()
    costs: dict[str, int] = field(default_factory=dict)
    directions: dict[str, str] = field(default_factory=dict)

    def validate(self) -> None:
        p = self.problem
        if (
            p not in problems
            or set(self.start) != set(p.axes)
            or any(
                not any(type(v) is type(x) and v == x for x in p.axes[k])
                for k, v in self.start.items()
            )
        ):
            raise ValueError("origin")
        if not (
            set(self.locks) | set(self.costs) | set(self.directions)
        ) <= self.start.keys() or len(set(self.locks)) != len(self.locks):
            raise ValueError("field")
        if any(type(w) is not int or w < 1 for w in self.costs.values()):
            raise ValueError("weight")
        if any(
            k in ("asset", "supplier", "urgent", "high") or d not in ("increase", "decrease")
            for k, d in self.directions.items()
        ):
            raise ValueError("direction")
        if type(self.target) not in (int, str, bool):
            raise ValueError("target")


@dataclass(frozen=True)
class Answer:
    status: str
    rows: tuple[Record, ...] = ()


def solve(q: Request, budget: int = 32, nearest: bool = False) -> Answer:
    q.validate()
    if type(budget) is not int or budget < 0:
        raise ValueError("budget")
    if nearest and (q.costs or q.directions):
        raise ValueError("nearest supports locks only")
    if budget < len(q.problem.points()):
        return Answer("inconclusive")
    m = model(q.problem)
    if nearest:
        one = m.nearest(q.start, q.target, locked=q.locks)
        rows = [] if one is None else [one]
    else:
        rows = m.alternatives(
            q.start, q.target, locked=q.locks, costs=q.costs, directions=q.directions, count=32
        )
    return Answer("reachable" if rows else "impossible", tuple(rows))


def verify(q: Request, result: Answer, nearest: bool = False) -> bool:
    q.validate()
    p = q.problem
    if nearest and (q.costs or q.directions):
        return False
    space = p.points()
    gold = rank(p, space, q.start, q.target, q.locks, q.costs, q.directions)
    if not gold:
        return result == Answer("impossible")
    if result.status != "reachable" or len(result.rows) != (1 if nearest else len(gold)):
        return False
    m = model(p)
    if nearest:
        best = min((r.count, r.cost) for r in gold)
        gold = [r for r in gold if (r.count, r.cost) == best]
    for i, r in enumerate(gold):
        dest = next(x for x in space if p.coordinates(x) == r.coords)
        expected = {
            "facts": dest,
            "distance" if nearest else "cost": r.cost,
            "count": r.count,
            "changed": {k: [q.start[k], v] for k, v in dest.items() if q.start[k] != v},
            "receipt": m.decide(dest).evidence,
        }
        if dumps(expected, sort_keys=True) == dumps(
            result.rows[0 if nearest else i], sort_keys=True
        ):
            if nearest:
                return True
        elif not nearest:
            return False
    return not nearest


type Fields = tuple[str, ...]


def evidence(q: Request) -> tuple[Fields, ...]:
    q.validate()
    p = q.problem
    wrong = [x for x in p.points() if p.answer(x) != p.answer(q.start)]
    return tuple(
        s
        for n in range(len(q.start) + 1)
        for s in combinations(sorted(q.start), n)
        if all(any(q.start[k] != x[k] for k in s) for x in wrong)
    )


def minimum(q: Request, weighted: bool = False) -> tuple[Fields, ...]:
    groups = evidence(q)

    def score(s: Fields) -> int:
        return sum(q.costs.get(k, 1) for k in s) if weighted else len(s)

    best = min(map(score, groups))
    return tuple(s for s in groups if score(s) == best)


def check_minimum(q: Request, answer: tuple[Fields, ...], weighted: bool = False) -> bool:
    q.validate()
    m = model(q.problem)
    names = sorted(q.start)
    candidates = []
    for mask in range(1 << len(names)):
        chosen = {k: q.start[k] for i, k in enumerate(names) if mask >> i & 1}
        if m.partial(chosen).possible_outcomes == {q.problem.answer(q.start)}:
            price = sum(q.costs.get(k, 1) for k in chosen) if weighted else len(chosen)
            candidates.append((price, tuple(chosen)))
    best = min(candidates)[0]
    return answer == tuple(
        sorted((s for c, s in candidates if c == best), key=lambda s: (len(s), s))
    )


def explain(q: Request, hidden: Fields = ()) -> str:
    if not set(hidden) <= q.start.keys():
        raise ValueError("unknown redaction")
    result = solve(q)
    if not verify(q, result):
        raise ValueError("uncertified")

    def show(f: Facts) -> str:
        return ", ".join(f"{k}={f[k]}" for k in sorted(f) if k not in hidden) or "[withheld]"

    route = model(q.problem).decide(q.start).evidence
    lines = [
        f"Route {route['value']} via {route['selected'][0]}. Visible outcome evidence: {show({k: q.start[k] for k in minimum(q)[0]})}.",
        f"Target {q.target!r}.",
    ]
    if result.rows:
        for r in result.rows[:2]:
            lines.append(
                f"Cost {r['cost']}, {r['count']} edits: {show({k: v[1] for k, v in r['changed'].items()}) if r['count'] else 'already satisfied'}."
            )
    else:
        p = q.problem
        free = rank(p, p.points(), q.start, q.target, (), {}, {})
        lines.append(
            "Blocked by constraints: "
            + show(
                {
                    **dict.fromkeys(q.locks, "locked"),
                    **{k: v for k, v in q.directions.items() if k not in q.locks},
                }
            )
            + "."
            if free
            else "No such typed outcome in this domain."
        )
    return "\n".join(lines)
