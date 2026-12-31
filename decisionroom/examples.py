"""Synthetic training policies."""

from collections.abc import Iterator
from itertools import product

from .matrix import Record

type Examples = Iterator[Record]


def example(domain):  # type: (str) -> Record
    buy = domain == "procurement"
    flag, count, amount, when, kind = (
        ("high", "bids", "amount", "due", "supplier")
        if buy
        else ("urgent", "repairs", "cost", "inspection", "asset")
    )
    categories = ["new", "local", "approved"] if buy else ["press", "pump", "motor"]
    routes = ["director", "finance", "manager"] if buy else ["safety", "quality", "manager"]
    return {
        "domain": domain,
        "version": 3,
        "mode": "first",
        "fields": {
            flag: {"type": "boolean"},
            count: {"type": "integer", "min": 0, "max": 100},
            amount: {"type": "decimal", "scale": 2, "min": "0.00", "max": "99999999.99"},
            when: {"type": "date", "min": "2020-01-01", "max": "2035-12-31"},
            kind: {"type": "category", "choices": categories},
        },
        "rules": [
            {"name": "Immediate review", "when": [[flag, "==", True]], "then": routes[0]},
            {
                "name": "Exposure",
                "when": [[kind, "==", categories[0]], [count, "<" if buy else ">=", 2]],
                "then": routes[0],
            },
            {
                "name": "Threshold",
                "when": [[amount, ">=", "2000.00" if buy else "750.00"]],
                "then": routes[1],
            },
            {"name": "Overdue", "when": [[when, "<", "2026-01-01"]], "then": routes[1]},
            {"name": "Standard", "when": [], "then": routes[2]},
        ],
    }


def cases(domain):  # type: (str) -> Examples
    doc = example(domain)
    keys = list(doc["fields"])
    for row in product(
        [False, True],
        [1, 2, 3],
        ["1999.99", "2000.00", "2000.01"]
        if domain == "procurement"
        else ["749.99", "750.00", "750.01"],
        ["2025-12-31", "2026-01-01", "2026-01-02"],
        doc["fields"][keys[-1]]["choices"],
    ):
        yield dict(zip(keys, row, strict=True))
