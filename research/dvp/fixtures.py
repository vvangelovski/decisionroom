"""One-field adjacent probes of the two shipped example documents."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from json import dumps

from decisionroom import Matrix
from decisionroom.examples import example
from decisionroom.matrix import Record
from research.policy.oracle import Facts

anchors: dict[str, Facts] = {
    "maintenance": {
        "asset": "press",
        "repairs": 1,
        "urgent": False,
        "cost": "749.99",
        "inspection": "2026-01-01",
    },
    "procurement": {
        "supplier": "new",
        "bids": 2,
        "high": False,
        "amount": "1999.99",
        "due": "2026-01-01",
    },
}


def boundaries(domain: str) -> dict[str, tuple[object, ...]]:
    if domain not in anchors:
        raise ValueError("unsupported example")
    doc = example(domain)
    out: dict[str, tuple[object, ...]] = {}
    for rule in doc["rules"]:
        for k, _, v in rule["when"]:
            f = doc["fields"][k]
            values: list[object]
            if f["type"] == "category":
                values = list(f["choices"])
            elif f["type"] == "boolean":
                values = [False, True]
            elif f["type"] == "decimal":
                tick = Decimal(1).scaleb(-f["scale"])
                values = [
                    str(n)
                    for i in (-1, 0, 1)
                    if Decimal(f["min"]) <= (n := Decimal(v) + tick * i) <= Decimal(f["max"])
                ]
            elif f["type"] == "date":
                values = [
                    s
                    for i in (-1, 0, 1)
                    if f["min"]
                    <= (s := (date.fromisoformat(v) + timedelta(days=i)).isoformat())
                    <= f["max"]
                ]
            elif f["type"] == "integer":
                values = [v + i for i in (-1, 0, 1) if f["min"] <= v + i <= f["max"]]
            else:
                raise ValueError("type")
            out[k] = tuple(dict.fromkeys((*out.get(k, ()), *values)))
    return out


def expected(domain: str, f: Facts) -> str:
    if domain == "maintenance":
        if f["urgent"] or (f["asset"] == "press" and int(str(f["repairs"])) >= 2):
            return "safety"
        return (
            "quality"
            if Decimal(str(f["cost"])) >= 750 or str(f["inspection"]) < "2026-01-01"
            else "manager"
        )
    if domain != "procurement":
        raise ValueError("domain")
    if f["high"] or (f["supplier"] == "new" and int(str(f["bids"])) < 2):
        return "director"
    return (
        "finance"
        if Decimal(str(f["amount"])) >= 2000 or str(f["due"]) < "2026-01-01"
        else "manager"
    )


@dataclass(frozen=True)
class Case:
    facts: Facts
    outcomes: tuple[str, ...]


def generate(domain: str) -> tuple[Case, ...]:
    axes = boundaries(domain)
    anchor = anchors[domain]
    cases = {}
    for k, values in axes.items():
        other = {j: v for j, v in anchor.items() if j != k}
        for f in [other, *[{**other, k: v} for v in values]]:
            outcomes = (
                {expected(domain, {**f, k: v}) for v in values}
                if k not in f
                else {expected(domain, f)}
            )
            cases[dumps(f, sort_keys=True)] = Case(f, tuple(sorted(outcomes)))
    return tuple(cases[k] for k in sorted(cases))


def failures(doc: Record, suite: tuple[Case, ...]) -> tuple[int, ...]:
    m = Matrix(doc).publish()
    failed = []
    for i, c in enumerate(suite):
        actual = (
            {m.evaluate(c.facts)}
            if len(c.facts) == len(doc["fields"])
            else m.partial(c.facts).possible_outcomes
        )
        if actual != set(c.outcomes):
            failed.append(i)
    return tuple(failed)
