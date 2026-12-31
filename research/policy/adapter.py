"""Production entry points only."""

from decisionroom import Matrix
from decisionroom.examples import example
from decisionroom.matrix import Record

from .exact import Table


def build(t: Table) -> Matrix:
    return Matrix(
        {
            "domain": t.domain,
            "mode": t.mode,
            "version": 1,
            "fields": {k: {"type": "integer", "min": 0, "max": n - 1} for k, n in t.axes},
            "rules": [
                {
                    "name": r.name,
                    "when": [[t.axes[i][0], op, v] for i, op, v in r.tests],
                    "then": r.result,
                }
                for r in t.rows
            ],
        }
    )


def narrow(domain: str, axes: dict[str, tuple[object, ...]]) -> Matrix:
    doc = example(domain)
    for k, options in axes.items():
        field = doc["fields"][k]
        if field["type"] == "category":
            field["choices"] = list(options)
        elif field["type"] != "boolean":
            field.update(min=options[0], max=options[-1])
    return Matrix(doc).publish()


def synthetic() -> Matrix:
    doc: Record = {
        "domain": "synthetic",
        "mode": "first",
        "version": 1,
        "fields": {
            k: {"type": "integer", "min": 0, "max": 3 if k == "x" else 1} for k in "wxyz"
        },
        "rules": [
            {"name": "far", "when": [["x", ">=", 3]], "then": 1},
            {"name": "pair", "when": [["y", "==", 1], ["z", "==", 1]], "then": 1},
            {"name": "else", "when": [], "then": 0},
        ],
    }
    return Matrix(doc).publish()


def limited_evidence(m: Matrix, facts: dict[str, object]) -> Record:
    from decisionroom.reason import minimum

    return minimum(m, facts, 1)
