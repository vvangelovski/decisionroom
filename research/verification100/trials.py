import json
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal

from oracle import SPECS, Point, hits, nearest, points, predict

from decisionroom.matrix import Matrix, Record

CLAIMS = [
    ("complete and partial", "incomplete scalar rejected"),
    ("compiled batch parity", "out of range rejected"),
    ("copy removable", "fallback necessary"),
    ("minimum three", "no smaller subset"),
    ("least deletion disagreement", "identity equivalent"),
    ("least weighted cost", "zero weight rejected"),
    ("locked impossible", "unlocked feasible"),
    ("swap overlap and attribution", "low invariant"),
    ("ordered explanation", "edited selection rejected"),
    ("version drift rejected", "original replays"),
]


def encode(x: object) -> str:
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def check(actual: object, expected: object, context: object) -> None:
    if encode(actual) != encode(expected):
        raise AssertionError({"input": context, "actual": actual, "expected": expected})


def rejected(fn: Callable[[], object]) -> bool:
    try:
        fn()
    except ValueError:
        return True
    return False


def trial(number: int, seed: int) -> Record:
    group, task = divmod(number - 1, 10)
    s = SPECS[group]
    name, x, axis, k, z, (a, b, c) = s
    if seed >= 100:

        def shift_value(v: int | str) -> int | str:
            if isinstance(v, int):
                return v + seed
            if name == "date":
                return (date.fromisoformat(v) + timedelta(days=seed)).isoformat()
            return format(Decimal(v) + Decimal(seed) / 100, ".2f")

        axis = tuple(map(shift_value, axis))
        if name != "weighted":
            k = 1 + seed % (len(axis) - 1)
        s = (name, x, axis, k, z, (a, b, c))
    domain = points(s)
    kind = name if name in ("decimal", "date") else "integer"
    field: Record = {"type": kind, "min": axis[0], "max": axis[-1]}
    if kind == "decimal":
        field["scale"] = 2
    cut = [[x, ">=", axis[k]]]
    rules: list[Record] = [
        {"name": "cut", "when": cut, "then": a},
        {"name": "flag", "when": [[z, "==", True]], "then": b},
        {"name": "copy", "when": cut, "then": a},
        {"name": "base", "when": [], "then": c},
    ]

    def build(order: str = "0123", version: int = seed) -> Matrix:
        return Matrix(
            {
                "domain": name,
                "version": version,
                "mode": "first",
                "fields": {x: field, z: {"type": "boolean"}},
                "rules": [rules[int(i)] for i in order],
            }
        )

    def facts(p: Point) -> Record:
        return {x: axis[p[0]], z: p[1]}

    m = build()
    low = facts((0, False))
    cross = facts((k, True))
    claim, control = CLAIMS[task]
    evidence: Record = {}

    def compare(key: str, actual: object, expected: object) -> None:
        check(actual, expected, [number, seed, key])
        evidence[key] = actual

    if task == 0:
        for i, v in enumerate(axis):
            part = {x: v}
            compare(
                str(v),
                sorted(str(o) for o in m.partial(part).possible_outcomes),
                sorted({predict(s, (i, f)) for f in (False, True)}),
            )
        compare("incomplete", rejected(lambda: m.evaluate({x: axis[0]})), True)
        for p in domain:
            compare(str(p), m.evaluate(facts(p)), predict(s, p))
    elif task == 1:
        comp = m.compiled()
        shift = seed % len(domain)
        seq = domain[shift:] + domain[:shift]
        records = list(map(facts, seq))
        want = [predict(s, p) for p in seq]
        compare("scalar", list(m.batch(records)), want)
        compare("compiled", list(comp.batch(records)), want)
        bad = low | {x: {"decimal": "0.00", "date": "2000-01-01"}.get(kind, -1)}
        compare("invalid", rejected(lambda: comp.evaluate(bad)), True)
    elif task == 2:
        compare("unreachable", m.check()["unreachable"], ["copy"])
        compare("dropCopy", m.diff(build("013")).changed, 0)
        compare("dropBase", m.diff(build("012")).changed, k)
    elif task == 3:
        valid = []
        for mask in range(16):
            indices = [i for i in range(4) if mask >> i & 1]
            sub = build("".join(map(str, indices))) if mask else None
            expected = all(
                next(
                    (
                        r["then"]
                        for i, r in enumerate(rules)
                        if i in indices and r["name"] in hits(s, p)
                    ),
                    None,
                )
                == predict(s, p)
                for p in domain
            )
            observed = sub is not None and m.diff(sub).equivalent
            check(observed, expected, [number, seed, mask])
            if observed:
                valid.append(mask)
        compare("minimum", min(i.bit_count() for i in valid), 3)
        compare("sizeTwo", any(i.bit_count() == 2 for i in valid), False)
        evidence["equivalentMasks"] = valid
    elif task == 4:
        mutant = build("13")
        d = m.diff(mutant)
        changed = [
            facts(p) for p in domain if m.evaluate(facts(p)) != mutant.evaluate(facts(p))
        ]
        compare("least", changed[0], facts((k, False)))
        compare("count", d.changed, (len(axis) - k) * (1 if a == b else 2))
        compare(
            "witnesses",
            bool(d.counterexamples) and all(w in changed for w in d.counterexamples),
            True,
        )
        compare("identity", m.diff(m).changed, 0)
    elif task == 5:
        weight = 3 if name == "weighted" else 1
        locked = [z] if name == "locked" else []
        minima = nearest(s, (0, False), weight)
        result = m.alternatives(low, a, locked=locked, costs={z: weight}, count=len(minima))
        compare(
            "best",
            sorted([(r["cost"], r["facts"]) for r in result], key=encode),
            sorted([(cost, facts(p)) for cost, p in minima], key=encode),
        )
        compare("invalid", rejected(lambda: m.alternatives(low, a, costs={z: 0})), True)
        if name == "weighted":
            rules[1]["then"] = a
            tied = build()
            for w in (1, 3):
                best = tied.alternatives(low, a, costs={z: w}, count=1)[0]
                compare(
                    f"weight{w}",
                    [best["cost"], best["facts"]],
                    [min(k, w), facts((0, True) if w < k else (k, False))],
                )
        if name == "locked":
            compare("fixedLow", m.alternatives(low, b, locked=locked), [])
    elif task == 6:
        compare("locked", m.alternatives(low, a, locked=[x, z]), [])
        compare("free", m.evaluate(m.alternatives(low, a)[0]["facts"]), a)
    elif task == 7:
        other = build("1023")
        compare("changed", m.diff(other).changed, 0 if a == b else len(axis) - k)
        compare(
            "selected",
            [m.decide(cross).selected, other.decide(cross).selected],
            [["cut"], ["flag"]],
        )
        compare(
            "swap",
            [other.evaluate(facts(p)) for p in domain],
            [predict(s, p, True) for p in domain],
        )
        compare("low", other.evaluate(low), c)
    elif task == 8:
        out = m.decide(cross)
        names = hits(s, (k, True))
        compare(
            "trace",
            [out.matches, out.selected, out.value, out.explain()],
            [names, ["cut"], a, f"Matched {', '.join(names)}. Applied cut → {a}"],
        )
        compare(
            "tamper", rejected(lambda: m.replay(out.evidence | {"selected": ["copy"]})), True
        )
    else:
        new = build(version=seed + 1)
        rec = m.decide(cross).evidence
        compare("version", rec["policy"]["version"], seed)
        compare("replay", m.replay(rec).value, a)
        compare("changed", m.diff(new).changed, 0)
        compare("drift", rejected(lambda: new.replay(rec)), True)
    return {
        "id": f"DECISION{number:03}",
        "policy": name,
        "claim": claim,
        "control": control,
        "seed": seed,
        "points": len(domain),
        "rows": 4,
        "blockers": [],
        "status": "API+model" if task == 3 else "API",
        "evidence": evidence,
    }
