"""Only boundary to dynamically typed production APIs."""

from importlib import import_module
from typing import Any

from .oracle import Case, Rows

Matrix = import_module("decisionroom").Matrix
reason = import_module("decisionroom.reason")
dmn = import_module("decisionroom.dmn")
Registry = import_module("decisionroom.registry").Registry
Calendar = import_module("decisionroom.release").BusinessCalendar


def table(c: Case, v: int, rows: Rows, mode: str = "first") -> Any:
    return Matrix(
        {
            "domain": c.domain,
            "version": v,
            "mode": mode,
            "fields": {
                c.a: {"type": "boolean"},
                c.b: {"type": "boolean"},
                c.q: {"type": "integer", "min": 0, "max": 2},
            },
            "rules": [
                {"name": name, "when": tests, "then": value} for name, tests, value in rows
            ],
        }
    )


def roundtrip(m: Any) -> Any:
    doc = m.document
    return dmn.load_dmn(
        dmn.export_dmn(m), **{k: doc[k] for k in ("domain", "version", "fields")}
    )
