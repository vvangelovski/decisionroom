"""Generate regression fixtures, then challenge them with isolated changes."""

from collections.abc import Iterator
from copy import deepcopy
from pprint import pformat
from typing import Any, TypedDict

from .matrix import Matrix, require


class Survivor(TypedDict):
    mutation: str
    witness: dict[str, Any]


class Score(TypedDict):
    killed: list[str]
    equivalent: list[str]
    survived: list[Survivor]
    score: float | None


class AuditReport(Score):
    profile: str
    generated: int
    denominator: int


class Coverage(TypedDict):
    cases: int
    uncovered: list[str]


def mutants(m: Matrix) -> Iterator[tuple[str, Matrix]]:
    doc = m.document
    for i, row in enumerate(doc["rules"]):
        if len(doc["rules"]) > 1:
            other = deepcopy(doc)
            other["rules"].pop(i)
            yield f"delete {i}", Matrix(other)
        for j, (_, op, _) in enumerate(row["when"]):
            other = deepcopy(doc)
            tests = other["rules"][i]["when"]
            if op == "in":
                tests.pop(j)
            else:
                tests[j][1] = {
                    ">": ">=",
                    ">=": ">",
                    "<": "<=",
                    "<=": "<",
                    "==": "!=",
                    "!=": "==",
                }[op]
            yield f"condition {i}.{j}", Matrix(other)


class Suite:
    def __init__(self, m, seed):
        # type: (Matrix, object) -> None
        self.policy = m.publish()
        if seed is None:
            seed = m._wire({k: f.low for k, f in m._fields.items()})
        self.cases: list[tuple[object, object]] = [
            (x, m.evaluate(x)) for x in m.boundaries(seed)
        ]

    def coverage(self):
        # type: () -> Coverage
        reached: set[str] = set()
        for x, _ in self.cases:
            reached.update(self.policy.decide(x).selected)
        return {
            "cases": len(self.cases),
            "uncovered": [r[0] for r in self.policy._rows if r[0] not in reached],
        }

    def mutations(self):
        # type: () -> Score
        return _score(self, mutants(self.policy), 50000)

    def strengthen(self):
        # type: () -> Suite
        _add_cases(self, self.mutations()["survived"])
        return self

    def export_pytest(self):
        # type: () -> str
        return (
            "import pytest\n\nfrom decisionroom import Matrix\n\n"
            + "POLICY = Matrix("
            + pformat(self.policy.document)
            + ").publish()\n"
            + "CASES = "
            + pformat(self.cases)
            + "\n\n"
            + '@pytest.mark.parametrize("facts, expected", CASES)\n'
            + "def test_policy(facts, expected):\n    assert POLICY.evaluate(facts) == expected\n"
        )


def _score(suite: Suite, edits: Iterator[tuple[str, Matrix]], state_limit: int) -> Score:
    killed = []
    equivalent = []
    survived: list[Survivor] = []
    for label, mutant in edits:
        if mutant.verify_cases(suite.cases):
            killed.append(label)
        else:
            diff = suite.policy.diff(mutant, limit=state_limit)
            if diff.equivalent:
                equivalent.append(label)
            else:
                survived.append({"mutation": label, "witness": diff.counterexamples[0]})
    total = len(killed) + len(survived)
    return {
        "killed": killed,
        "equivalent": equivalent,
        "survived": survived,
        "score": len(killed) / total if total else None,
    }


def _add_cases(suite: Suite, survivors: list[Survivor]) -> None:
    for item in survivors:
        x = item["witness"]
        case = (x, suite.policy.evaluate(x))
        if case not in suite.cases:
            suite.cases.append(case)


def _edits(m: Matrix) -> Iterator[tuple[str, Matrix]]:
    rows = m.document["rules"]
    for i, row in enumerate(rows):
        if len(rows) > 1:
            doc = m.document
            doc["rules"].pop(i)
            yield f"delete {i}", Matrix(doc)
        for j, (key, op, value) in enumerate(row["when"]):
            pos = f"{i}.{j}"
            doc = m.document
            doc["rules"][i]["when"].pop(j)
            yield f"remove {pos}", Matrix(doc)
            field = m._fields[key]
            if op == "in":
                if len(value) > 1:
                    for n in range(len(value)):
                        doc = m.document
                        doc["rules"][i]["when"][j][2].pop(n)
                        yield f"member {pos} {n}", Matrix(doc)
                if field.kind == "boolean":
                    doc = m.document
                    doc["rules"][i]["when"][j][2] = [not v for v in value]
                    yield f"invert {pos}", Matrix(doc)
                continue
            ordered = field.kind not in ("boolean", "category")
            operators = ("==", "!=", "<", "<=", ">", ">=") if ordered else ("==", "!=")
            for replacement in operators:
                if replacement != op:
                    doc = m.document
                    doc["rules"][i]["when"][j][1] = replacement
                    yield f"operator {pos} {replacement}", Matrix(doc)
            if field.kind == "boolean":
                doc = m.document
                doc["rules"][i]["when"][j][2] = not value
                yield f"invert {pos}", Matrix(doc)
            if ordered:
                for step in (-1, 1):
                    edge = field.encode(value) + step
                    if field.low <= edge <= field.high:
                        doc = m.document
                        doc["rules"][i]["when"][j][2] = field.wire(edge)
                        yield f"boundary {pos} {step:+d}", Matrix(doc)
        doc = m.document
        old = row["then"]
        doc["rules"][i]["then"] = old + 1 if isinstance(old, int) else old + "!"
        kind = "output" if row["when"] else "default"
        yield f"{kind} {i}", Matrix(doc)
        if i + 1 < len(rows):
            doc = m.document
            rules = doc["rules"]
            rules[i], rules[i + 1] = rules[i + 1], rules[i]
            yield f"swap {i} {i + 1}", Matrix(doc)


def extended_mutants(m: Matrix, *, limit: int = 256) -> Iterator[tuple[str, Matrix]]:
    """Yield extended-v1 single edits in source order. Never silently truncate."""
    require(type(limit) is int and limit > 0, "Expected positive mutation limit")
    for n, edit in enumerate(_edits(m), 1):
        require(n <= limit, "Mutation budget exceeded")
        yield edit


def audit_mutations(
    suite: Suite, *, limit: int = 256, state_limit: int = 50000, strengthen: bool = False
) -> AuditReport:
    """Score the original cases. Add survivor witnesses only after a complete audit."""
    require(type(strengthen) is bool, "Expected Boolean strengthen")
    require(type(state_limit) is int and state_limit > 0, "Expected positive state limit")
    require(not suite.policy.verify_cases(suite.cases), "Cases disagree with original policy")
    score = _score(suite, extended_mutants(suite.policy, limit=limit), state_limit)
    total = len(score["killed"]) + len(score["survived"])
    if strengthen:
        _add_cases(suite, score["survived"])
    return {
        **score,
        "profile": "extended-v1",
        "generated": total + len(score["equivalent"]),
        "denominator": total,
    }
