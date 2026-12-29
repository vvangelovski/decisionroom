"""Generate regression fixtures, then challenge them with isolated changes."""

from copy import deepcopy
from pprint import pformat

from .matrix import Matrix


def mutants(m):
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
        self.policy = m.publish()
        if seed is None:
            seed = m._wire({k: f.low for k, f in m._fields.items()})
        self.cases = [(x, m.evaluate(x)) for x in m.boundaries(seed)]

    def coverage(self):
        reached = set()
        for x, _ in self.cases:
            reached.update(self.policy.decide(x).selected)
        return {
            "cases": len(self.cases),
            "uncovered": [r[0] for r in self.policy._rows if r[0] not in reached],
        }

    def mutations(self):
        killed = []
        equivalent = []
        survived = []
        for label, mutant in mutants(self.policy):
            if mutant.verify_cases(self.cases):
                killed.append(label)
            else:
                diff = self.policy.diff(mutant)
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

    def strengthen(self):
        for item in self.mutations()["survived"]:
            x = item["witness"]
            case = (x, self.policy.evaluate(x))
            if case not in self.cases:
                self.cases.append(case)
        return self

    def export_pytest(self):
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
