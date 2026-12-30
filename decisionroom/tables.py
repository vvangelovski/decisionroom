"""D1: exact coverage analysis over a bounded integer × boolean domain."""

from collections.abc import Iterator
from dataclasses import asdict, dataclass
from itertools import product
from typing import TypedDict


class Receipt(TypedDict):
    format: int
    table: dict[str, object]
    facts: dict[str, object]
    rule: str
    route: str


@dataclass(frozen=True)
class Rule:
    name: str
    lo: int
    hi: int  # exclusive
    flag: bool | None
    route: str

    def matches(self, n: int, b: bool) -> bool:
        return self.lo <= n < self.hi and (self.flag is None or self.flag is b)


@dataclass(frozen=True)
class Table:
    domain: str
    version: int
    metric: str
    flag: str
    stop: int
    rules: tuple[Rule, ...]

    def validate(self, facts: object) -> tuple[int, bool]:
        if type(facts) is not dict or set(facts) != {self.metric, self.flag}:
            raise ValueError("Wrong fields")
        n, b = facts[self.metric], facts[self.flag]
        if type(n) is not int or not 0 <= n < self.stop or type(b) is not bool:
            raise ValueError("Invalid fact")
        return n, b

    def check(self) -> Iterator[dict[str, object]]:
        if (
            type(self.stop) is not int
            or self.stop <= 0
            or self.metric == self.flag
            or len({r.name for r in self.rules}) != len(self.rules)
        ):
            raise ValueError("Invalid schema or duplicate rule")
        for r in self.rules:
            if (
                type(r.lo) is not int
                or type(r.hi) is not int
                or not 0 <= r.lo < r.hi <= self.stop
                or (r.flag is not None and type(r.flag) is not bool)
            ):
                raise ValueError("Invalid rule")
        edges = sorted({0, self.stop} | {x for r in self.rules for x in (r.lo, r.hi)})
        for (lo, hi), b in product(zip(edges, edges[1:], strict=False), [False, True]):
            hits = [r for r in self.rules if r.matches(lo, b)]
            if len(hits) == 1:
                continue
            kind = (
                "gap"
                if not hits
                else "conflict"
                if len({r.route for r in hits}) > 1
                else "overlap"
            )
            yield {
                "kind": kind,
                "witness": {self.metric: lo, self.flag: b},
                "until_exclusive": hi,
                "rules": [r.name for r in hits],
            }

    def evaluate(self, facts: object) -> Rule:
        n, b = self.validate(facts)
        hits = [r for r in self.rules if r.matches(n, b)]
        if len(hits) != 1:
            raise ValueError("Expected a unique match")
        return hits[0]


def publish(t: Table) -> Table:
    issues = list(t.check())
    if issues:
        raise ValueError(issues)
    return t


def receipt(t: Table, facts: dict[str, object]) -> Receipt:
    match = t.evaluate(facts)
    return {
        "format": 1,
        "table": {**asdict(t), "rules": [asdict(r) for r in t.rules]},
        "facts": facts.copy(),
        "rule": match.name,
        "route": match.route,
    }


def verify(d: dict[str, object]) -> bool:
    try:
        table = d["table"]
        facts = d["facts"]
        if not isinstance(table, dict) or not isinstance(facts, dict):
            return False
        raw = dict(table)
        raw["rules"] = tuple(Rule(**r) for r in raw["rules"])
        t = publish(Table(**raw))
        return type(d["format"]) is int and d == receipt(t, facts)
    except (ValueError, TypeError, KeyError, AttributeError):
        return False
