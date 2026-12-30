"""Dynamic production boundary, only for experiments."""

from importlib import import_module
from typing import Any

from .toolkit import Point, Policy

Matrix = import_module("decisionroom").Matrix
Pipeline = import_module("decisionroom.compose").Pipeline
Registry = import_module("decisionroom.registry").Registry


def facts(keys: str, p: Point) -> dict[str, int]:
    return dict(zip(keys, p, strict=True))


def matrix(
    rows: Policy, sizes: Point, keys: str = "x", version: int = 1, mode: str = "first"
) -> Any:
    return Matrix(
        {
            "domain": "study",
            "version": version,
            "mode": mode,
            "fields": {
                k: {"type": "integer", "min": 0, "max": n - 1}
                for k, n in zip(keys, sizes, strict=True)
            },
            "rules": [
                {
                    "name": r.name,
                    "when": [[keys[i], op, v] for i, op, v in r.terms],
                    "then": r.value,
                }
                for r in rows
            ],
        }
    )
