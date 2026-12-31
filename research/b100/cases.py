"""Synthetic full inputs and an exact integer transport."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from itertools import product

from decisionroom.examples import example
from decisionroom.matrix import Record
from research.policy.oracle import Facts, problems

type Row = dict[str, int]
type Run = Callable[[Row], object]
keys = ("flagged", "quantity", "cents", "days", "kind")
domains = ("maintenance", "procurement")


def normalize(domain: str, f: Facts) -> Row:
    p = problems[domains.index(domain)]
    if f.keys() != p.axes.keys() or any(
        not any(type(v) is type(x) and v == x for x in p.axes[k]) for k, v in f.items()
    ):
        raise ValueError("outside declared product")
    names = (
        ("urgent", "repairs", "cost", "inspection", "asset")
        if domain == domains[0]
        else ("high", "bids", "amount", "due", "supplier")
    )
    flag, n, money, day, kind = (f[k] for k in names)
    return dict(
        zip(
            keys,
            (
                int(flag is True),
                int(str(n)),
                int(Decimal(str(money)) * 100),
                (date.fromisoformat(str(day)) - date(2026, 1, 1)).days,
                p.axes[names[-1]].index(kind),
            ),
            strict=True,
        )
    )


def document(d: str) -> Record:
    buy = domains.index(d)
    doc = example(d)
    doc["fields"] = {
        k: {"type": "integer", "min": lo, "max": hi}
        for k, lo, hi in zip(keys, (0, 1, 0, -1, 0), (1, 2, 200000, 0, 1), strict=True)
    }
    for r, tests in zip(
        doc["rules"],
        [
            [["flagged", "==", 1]],
            [["kind", "==", 0], ["quantity", "<" if buy else ">=", 2]],
            [["cents", ">=", 200000 if buy else 75000]],
            [["days", "<", 0]],
            [],
        ],
        strict=True,
    ):
        r["when"] = tests
    return doc


def manual(d: str) -> Run:
    buy = domains.index(d)

    def run(x: Row) -> str:
        if x["flagged"] or (
            not x["kind"] and (x["quantity"] < 2 if buy else x["quantity"] >= 2)
        ):
            return "director" if buy else "safety"
        if x["days"] < 0 or x["cents"] >= (200000 if buy else 75000):
            return "finance" if buy else "quality"
        return "manager"

    return run


def scale(n: int, overlap: bool = False) -> Record:
    if n not in (10, 100, 1000, 10000):
        raise ValueError("size")
    return {
        "domain": "scale",
        "mode": "first",
        "version": 1,
        "fields": {"x": {"type": "integer", "min": 0, "max": n}},
        "rules": [
            {
                "name": f"r{i}",
                "when": [["x", ">=" if overlap and i == 0 else "==", i]],
                "then": i,
            }
            for i in range(n)
        ],
    }


def scale_check(n: int, overlap: bool, engine: str, covered: bool = False) -> list[int | None]:
    from decisionroom import Matrix

    if engine not in ("python", "standard", "compiled") or n > 256 and engine != "python":
        raise NotImplementedError("adapter or 256-row bound")
    doc = scale(n, overlap)
    if covered:
        doc["fields"]["x"]["max"] = n - 1
    if engine == "compiled" and not covered:
        raise NotImplementedError("compiled expects complete partition")

    def scan(row: Row) -> int | None:
        for rule in doc["rules"]:
            _, op, v = rule["when"][0]
            if row["x"] == v or op == ">=" and row["x"] >= v:
                return int(rule["then"])
        return None

    run: Run = scan
    if engine != "python":
        m = Matrix(doc)
        run = m.evaluate if engine == "standard" else m.compiled().evaluate
    out = []
    for x in (0, n - 1) if covered else (0, n - 1, n):
        expected = 0 if overlap else x if x < n else None
        try:
            value = run({"x": x})
        except ValueError as exc:
            if "No match" not in str(exc):
                raise
            value = None
        if type(value) is not type(expected) or value != expected:
            raise AssertionError((x, value, expected))
        out.append(expected)
    return out


def scenarios() -> dict[str, list[object]]:
    from decisionroom import Matrix

    out: dict[str, list[object]] = {}
    for p in problems[:2]:
        d = p.name
        doc = document(d)
        routes = Matrix(doc)
        doc["mode"] = "sum"
        for r, w in zip(doc["rules"], (8, 4, 2, 1, 0), strict=True):
            r["then"] = w
        scores = Matrix(doc)
        for f in p.points():
            x = normalize(d, f)
            bits = (
                (
                    f["urgent"],
                    f["asset"] == "press" and f["repairs"] == 2,
                    f["cost"] == "750.00",
                    f["inspection"] == "2025-12-31",
                )
                if d == "maintenance"
                else (
                    f["high"],
                    f["supplier"] == "new" and f["bids"] == 1,
                    f["amount"] == "2000.00",
                    f["due"] == "2025-12-31",
                )
            )
            for label, m, gold in (
                ("route", routes, p.answer(f)),
                ("score", scores, sum(1 << i for i, b in enumerate(reversed(bits)) if b)),
            ):
                assert m.evaluate(x) == gold == m.compiled().evaluate(x)
                out.setdefault(d + label, []).append(gold)
    for name, a, b, labels in (
        (
            "insurance",
            "expired",
            "damage",
            ("ineligible", "eligible", "deny", "adjuster", "desk"),
        ),
        ("credit", "arrears", "exposure", ("decline", "eligible", "hold", "review", "auto")),
    ):
        for route in (False, True):
            pairs = [(a, labels[2] if route else labels[0])]
            if route:
                pairs.append((b, labels[3]))
            rules = [{"name": k, "when": [[k, "==", True]], "then": v} for k, v in pairs]
            rules.append({"name": "rest", "when": [], "then": labels[4 if route else 1]})
            spec: Record = {
                "domain": name,
                "fields": {k: {"type": "boolean"} for k in (a, b)},
                "version": 1,
                "mode": "first",
                "rules": rules,
            }
            plan = Matrix(spec)
            for i, j in product((False, True), repeat=2):
                gold = (
                    (labels[2] if i else labels[3] if j else labels[4])
                    if route
                    else labels[0]
                    if i
                    else labels[1]
                )
                row = {a: i, b: j}
                assert plan.evaluate(row) == gold == plan.compiled().evaluate(row)
                out.setdefault(name + ("route" if route else "eligible"), []).append(gold)
    old = document("maintenance")
    new = document("maintenance")
    new["version"] = 4
    new["rules"][2]["when"][0][1] = ">"
    before, after = Matrix(old), Matrix(new)
    for f in problems[0].points():
        x = normalize("maintenance", f)
        receipt = before.decide(x).evidence
        assert before.replay(receipt).value == problems[0].answer(f)
        out.setdefault("historical", []).append(receipt["value"])
        if before.evaluate(x) != after.evaluate(x):
            out.setdefault("impact", []).append(x)
    assert len(out["impact"]) == 3
    return out
