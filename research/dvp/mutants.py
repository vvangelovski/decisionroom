"""Single edits and a finite mutation census."""

from dataclasses import dataclass, replace

from research.policy.exact import OPS, Point, Table, observe, points

from .choices import Request, solve, verify
from .tables import validate


def edits(t: Table) -> dict[str, Table]:
    validate(t)
    out = {}
    for i, r in enumerate(t.rows):
        if i:
            rows = list(t.rows)
            rows[i - 1], rows[i] = rows[i], rows[i - 1]
            out[f"order/{i}"] = replace(t, rows=tuple(rows))
        for j, (k, op, n) in enumerate(r.tests):
            for op2, n2 in [
                *((x, n) for x in sorted(OPS) if x != op),
                *((op, n + d) for d in (-1, 1) if 0 <= n + d < t.axes[k][1]),
            ]:
                changed = replace(r, tests=(*r.tests[:j], (k, op2, n2), *r.tests[j + 1 :]))
                out[f"term/{i}/{j}/{op2}/{n2}"] = replace(
                    t, rows=(*t.rows[:i], changed, *t.rows[i + 1 :])
                )
    return out


@dataclass(frozen=True)
class Finding:
    status: str
    witness: Point | None = None


def census(
    t: Table, suite: tuple[Point, ...], budget: int = 32, audit: bool = False
) -> dict[str, Finding]:
    validate(t)
    space = points(t)
    if (
        type(budget) is not int
        or budget < 0
        or len(suite) > 32
        or any(p not in space or any(type(v) is not int for v in p) for p in suite)
    ):
        raise ValueError("suite")
    out = {}
    for name, m in edits(t).items():

        def differs(p: Point, m: Table = m) -> bool:
            return observe(t, p)[: 3 if audit else 1] != observe(m, p)[: 3 if audit else 1]

        hit = next((p for p in suite if differs(p)), None)
        if hit is not None:
            out[name] = Finding("killed", hit)
        elif len(space) > budget:
            out[name] = Finding("inconclusive")
        else:
            w = next((p for p in space if differs(p)), None)
            out[name] = Finding("surviving", w) if w else Finding("equivalent")
    return out


def strengthen(t: Table, suite: tuple[Point, ...]) -> tuple[Point, ...]:
    return tuple(
        dict.fromkeys(
            (
                *suite,
                *(
                    r.witness
                    for r in census(t, suite).values()
                    if r.status == "surviving" and r.witness is not None
                ),
            )
        )
    )


def constraints(q: Request) -> dict[str, Request]:
    q.validate()
    out = {}
    for k in sorted(q.start):
        out["lock/" + k] = replace(q, locks=tuple(sorted(set(q.locks) ^ {k})))
        out["cost/" + k] = replace(q, costs={**q.costs, k: q.costs.get(k, 1) + 1})
    return out


def query_census(
    q: Request, origins: tuple[Point, ...], budget: int = 32
) -> dict[str, Finding]:
    p = q.problem
    q.validate()
    space = {p.coordinates(x): x for x in p.points()}
    if (
        type(budget) is not int
        or budget < 0
        or len(origins) > 32
        or any(x not in space or any(type(v) is not int for v in x) for x in origins)
    ):
        raise ValueError("origin")
    out = {}
    for name, m in constraints(q).items():
        for x in dict.fromkeys((*origins, *space)):
            if x not in origins and budget < len(space):
                out[name] = Finding("inconclusive")
                break
            original = replace(q, start=space[x])
            mutant = replace(m, start=space[x])
            if not verify(original, solve(mutant)):
                out[name] = Finding("killed" if x in origins else "surviving", x)
                break
        else:
            out[name] = Finding("equivalent")
    return out
