"""Typed decision tables and replayable receipts. No Django dependency."""

import json
from dataclasses import asdict, dataclass, fields, is_dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, get_type_hints

from .compat import MISSING as MISSING
from .compose import Pipeline as Pipeline
from .declarative import DecisionTable as DecisionTable
from .declarative import otherwise as otherwise
from .declarative import rule as rule
from .matrix import Matrix as Matrix
from .matrix import Outcome as Outcome
from .tables import Rule, Table, receipt, verify

type Evidence = dict[str, object]
if TYPE_CHECKING:
    type _Payload = dict[str, object]
else:
    _Payload = dict


@dataclass(frozen=True, slots=True)
class Decision[R: StrEnum]:
    route: R
    rule: str
    _json: str

    @property
    def evidence(self) -> Evidence:
        data: Evidence = json.loads(self._json)
        return data

    def explain(self) -> str:
        d = self.evidence
        t = d["table"]
        facts = d["facts"]
        if not isinstance(facts, dict) or not isinstance(t, dict):
            raise ValueError("Invalid evidence")
        values = ", ".join(f"{k}={v}" for k, v in facts.items())
        return (
            f"{t['domain']} P{t['version']} matched {self.rule} ({values}) → {self.route.value}"
        )


@dataclass(frozen=True, slots=True)
class Case[R: StrEnum]:
    name: str
    route: R
    flag: bool | None = None
    minimum: int = 0
    until: int | None = None


def canonical(data: object) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class Policy[F, R: StrEnum]:
    domain: str
    version: int
    facts: type[F]
    routes: type[R]
    metric: str
    flag: str
    stop: int
    cases: tuple[Case[R], ...]

    def __post_init__(self) -> None:
        errors = []
        if not self.domain or type(self.version) is not int or self.version < 1:
            errors.append(ValueError("Expected a domain and a positive integer version"))
        if not is_dataclass(self.facts):
            raise TypeError("must be called with a dataclass type or instance")
        if {x.name for x in fields(self.facts)} != {
            self.metric,
            self.flag,
        } or get_type_hints(self.facts) != {self.metric: int, self.flag: bool}:
            errors.append(ValueError(f"Expected {self.metric} (int) and {self.flag} (bool)"))
        object.__setattr__(self, "cases", tuple(self.cases))
        for c in self.cases:
            if type(c.route) is not self.routes:
                errors.append(ValueError(f"{c.name} requires a {self.routes.__name__} route"))
            if not c.name.strip():
                errors.append(ValueError("Name each rule"))
        if not errors:
            try:
                for problem in self.table.check():
                    errors.append(
                        ValueError(
                            f"{problem['kind']} at {problem['witness']} in {problem['rules']}"
                        )
                    )
            except ValueError as exc:
                errors.append(exc)
        if errors:
            raise ExceptionGroup(f"{self.domain} P{self.version}", errors)

    @property
    def table(self) -> Table:
        return Table(
            self.domain,
            self.version,
            self.metric,
            self.flag,
            self.stop,
            tuple(
                Rule(
                    c.name,
                    c.minimum,
                    self.stop if c.until is None else c.until,
                    c.flag,
                    c.route.value,
                )
                for c in self.cases
            ),
        )

    def decide(self, facts: F) -> Decision[R]:
        if type(facts) is not self.facts or not is_dataclass(facts) or isinstance(facts, type):
            raise TypeError(f"Expected {self.facts.__name__}")
        return self.from_dict(asdict(facts))

    def from_dict(self, values: _Payload) -> Decision[R]:
        try:
            data = receipt(self.table, values)
        except ValueError as e:
            raise ValueError(
                f"{self.domain} P{self.version} requires integer {self.metric} in [0, {self.stop}) and boolean {self.flag}"
            ) from e
        return Decision(self.routes(data["route"]), data["rule"], canonical(data))

    def replay(self, evidence: _Payload) -> Decision[R]:
        if not verify(evidence):
            raise ValueError("Invalid decision evidence")
        facts = evidence["facts"]
        if not isinstance(facts, dict):
            raise ValueError("Invalid decision evidence")
        original = self.from_dict(facts)
        if original._json != canonical(evidence):
            raise ValueError("Receipt does not match the pinned policy")
        return original
