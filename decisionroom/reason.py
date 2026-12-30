"""Reduced ordered multi-valued decision diagrams and exact local explanations."""

from bisect import bisect_right
from collections.abc import Mapping
from functools import cache
from itertools import combinations

from .analysis import outcome, prune
from .matrix import Matrix, Outcome, Record, Result, require

type Node = tuple[None, tuple[str, Result | None]] | tuple[str, tuple[tuple[int, int], ...]]
type Bounds = dict[str, tuple[str | int, str | int]]


class Diagram:
    def __init__(self, table, limit=50000):  # type: (Matrix, int) -> None
        self.table = table
        # Prefer fields that eliminate many rows early, then the smaller fanout.
        order = sorted(
            table._index,
            key=lambda col: (
                sum(bits.bit_count() for bits in col[3]) / len(col[3]),
                len(col[2]),
                col[0],
            ),
        )
        self.order = tuple(c[0] for c in order)
        suffix = [table._full]
        for _, _, _, masks in reversed(order):
            fixed = suffix[-1]
            for mask in masks:
                fixed &= mask
            suffix.append(fixed)
        shared: dict[Node, int] = {}
        nodes: list[Node] = []
        self.visits = 0
        work = 0

        @cache
        def build(i: int, bits: int) -> int:
            node: Node
            nonlocal work
            self.visits += 1
            require(self.visits <= limit, "Diagram state budget exceeded")
            if i == len(order):
                node = (None, outcome(table, bits))
            else:
                key, _, edges, masks = order[i]
                work += len(edges)
                require(work <= 5000000, "Diagram transition budget exceeded")
                children = tuple(
                    build(i + 1, prune(table, bits & mask, suffix[-2 - i])) for mask in masks
                )
                if len(set(children)) == 1:
                    return children[0]
                node = (
                    key,
                    tuple(
                        (lo, child)
                        for j, (lo, child) in enumerate(zip(edges, children, strict=True))
                        if not j or children[j - 1] != child
                    ),
                )
            if node not in shared:
                shared[node] = len(nodes)
                nodes.append(node)
            return shared[node]

        self.root = build(0, table._full)
        self.nodes = tuple(nodes)

    def regions(self, limit=10000):  # type: (int) -> list[Record]
        result: list[Record] = []
        t = self.table

        def walk(node: int, path: Bounds) -> None:
            branch = self.nodes[node]
            if branch[0] is None:
                require(len(result) < limit, "Region budget exceeded")
                result.append({"bounds": path, "outcome": branch[1]})
                return
            k, edges = branch
            f = t._fields[k]
            for j, (lo, child) in enumerate(edges):
                hi = edges[j + 1][0] - 1 if j + 1 < len(edges) else f.high
                walk(child, path | {k: (f.wire(lo), f.wire(hi))})

        walk(self.root, {})
        return result

    def evaluate(self, facts):  # type: (object) -> Result
        x = self.table._encode(facts)
        n = self.root
        while True:
            branch = self.nodes[n]
            if branch[0] is None:
                status, result = branch[1]
                if status != "ok" or result is None:
                    raise ValueError(status)
                return result
            k, v = branch
            n = v[bisect_right(v, (x[k], len(self.nodes))) - 1][1]


class Analysis:
    def __init__(self, m, limit):  # type: (Matrix, int) -> None
        self.table = m
        self.report = m.check(limit)
        self.diagram = Diagram(m, limit)
        self.gaps = [i for i in self.report["issues"] if i["kind"] == "gap"]
        self.conflicts = [i for i in self.report["issues"] if i["kind"] == "overlap"]
        self.unreachable_rules = self.report["unreachable"]
        self.complexity = {
            "states": self.diagram.visits,
            "nodes": len(self.diagram.nodes),
            "order": self.diagram.order,
        }
        self.subsumed_rules: dict[str, tuple[str, ...]] = {}
        feasible = [m._full for _ in range(len(m._index))]
        for j, (_, _, _, masks) in enumerate(m._index):
            feasible[j] = 0
            for mask in masks:
                feasible[j] |= mask
        for i, (name, _, _) in enumerate(m._rows):
            bit = 1 << i
            if not all(v & bit for v in feasible):
                continue
            common = bit - 1
            for _, _, _, masks in m._index:
                for mask in masks:
                    if mask & bit:
                        common &= mask
            if common:
                self.subsumed_rules[name] = tuple(
                    r[0] for j, r in enumerate(m._rows[:i]) if common & 1 << j
                )

    @property
    def conflict_cores(self):  # type: () -> list[Record]
        return [{"rules": tuple(c["rules"][:2]), "facts": c["facts"]} for c in self.conflicts]

    def review(self, candidate, *, limit=50000):  # type: (Matrix, int) -> Record
        """New failures and changed outputs relative to a valid baseline."""
        require(not self.report["issues"], "Repair the baseline first")
        delta = self.table.diff(candidate, limit=limit)
        issues = [r for r in delta.regions if r["after"][0] != "ok"]
        return {
            "safe": not issues,
            "changed": delta.changed,
            "issues": issues,
            "witnesses": delta.counterexamples,
        }

    @property
    def redundant_rules(self):  # type: () -> list[str]
        result = []
        for i, r in enumerate(self.table._rows):
            doc = self.table.document
            if len(doc["rules"]) > 1:
                doc["rules"].pop(i)
                if self.table.diff(Matrix(doc)).equivalent:
                    result.append(r[0])
        return result

    def simplify(self):  # type: () -> Matrix
        old = self.table.publish()
        document = old.document
        for i in reversed(range(len(document["rules"]))):
            for j in reversed(range(len(document["rules"][i]["when"]))):
                candidate = Matrix(document).document
                candidate["rules"][i]["when"].pop(j)
                if old.diff(Matrix(candidate)).equivalent:
                    document = candidate
            if len(document["rules"]) > 1:
                candidate = Matrix(document).document
                candidate["rules"].pop(i)
                if old.diff(Matrix(candidate)).equivalent:
                    document = candidate
        document["version"] += 1
        result = Matrix(document).publish()
        old.diff(result).prove_equivalent()
        return result


def minimum(m, facts, limit=4096):  # type: (Matrix, object, int) -> Record
    target = m.evaluate(facts)
    wire = m._wire(m._encode(facts))
    keys = m.partial({}).required_facts
    examined = 0
    for n in range(len(keys) + 1):
        for subset in combinations(keys, n):
            examined += 1
            require(examined <= limit, "Evidence search budget exceeded")
            part = {k: wire[k] for k in subset}
            if m.partial(part).value == target:
                return part
    raise ValueError("No sufficient facts")


def questions(
    m: Matrix, known: Mapping[str, object], costs: Mapping[str, int]
) -> tuple[str, ...]:
    require(
        set(costs) <= m._fields.keys()
        and all(type(v) is int and v > 0 for v in costs.values()),
        "Expected positive costs",
    )
    partial = m.partial(known)
    return tuple(sorted(partial.required_facts, key=lambda k: (costs.get(k, 1), k)))


class Session:
    """One mutable local record. Each patch is validated before commit."""

    def __init__(self, m, facts):  # type: (Matrix, object) -> None
        self.matrix = m.publish()
        self._index = {col[0]: col[1:] for col in m._index}
        self._tree = [m._full] * (2 * len(m._index))
        self._pos = {k: i + len(m._index) for i, k in enumerate(self._index)}
        self._x: dict[str, int] = {}
        self.patch(m._wire(m._encode(facts)))

    def patch(self, changes):  # type: (Mapping[str, object]) -> Result
        require(changes.keys() <= self._index.keys(), "Unknown fields")
        encoded = {k: self._index[k][0].encode(v) for k, v in changes.items()}
        pending = {k: n for k, n in encoded.items() if self._x.get(k) != n}
        for k, n in pending.items():
            _, edges, masks = self._index[k]
            i = self._pos[k]
            self._tree[i] = masks[bisect_right(edges, n) - 1]
            while i > 1:
                i //= 2
                self._tree[i] = self._tree[i * 2] & self._tree[i * 2 + 1]
        self._x.update(pending)
        self.recomputed = tuple(pending)
        return self.evaluate()

    def update(self, **changes):  # type: (**object) -> Result
        return self.patch(changes)

    def evaluate(self):  # type: () -> Result
        return self.matrix._value(self._tree[1])

    def decide(self):  # type: () -> Outcome
        decision: Outcome = self.matrix.decide(self.matrix._wire(self._x))
        return decision
