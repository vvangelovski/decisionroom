"""Policy review gates, shadow comparison and deterministic rollout."""

import collections.abc as abc
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Protocol, TypedDict
from zlib import crc32

from .matrix import Matrix, Outcome, Record, require

type Cases = abc.Iterable[tuple[object, object]]


class Verification(TypedDict):
    ok: bool
    failed: list[str]
    metrics: dict[str, float | None]


class Store(Protocol):
    def check_approval(self, domain: str, version: int) -> None: ...
    def current(self, domain: str) -> int | None: ...
    def get(self, domain: str, version: int | None = None) -> Matrix: ...
    def submit(self, matrix: Matrix, actor: str, reason: str) -> None: ...
    def activate(
        self, domain: str, version: int, actor: str, reason: str, *, expected: int | None
    ) -> None: ...


@dataclass(frozen=True)
class BusinessCalendar:
    holidays: frozenset[date] = frozenset()

    def shift(self, start: date, days: int) -> date:
        while days:
            step = 1 if days > 0 else -1
            start += timedelta(days=step)
            if start.weekday() < 5 and start not in self.holidays:
                days -= step
        return start


def instant(value: datetime) -> str:
    require(
        isinstance(value, datetime) and value.utcoffset() is not None,
        "Expected timezone-aware instant",
    )
    return value.astimezone(UTC).isoformat(timespec="microseconds")


@dataclass(frozen=True)
class Gate:
    metric: str
    minimum: float


def no_new_conflicts():  # type: () -> Gate
    return Gate("no_conflicts", 1)


def coverage_at_least(fraction):  # type: (float) -> Gate
    return Gate("coverage", fraction)


def mutation_score_at_least(fraction):  # type: (float) -> Gate
    return Gate("mutation", fraction)


class Release:
    def __init__(
        self,
        store: Store,
        candidate: Matrix,
        baseline=None,  # type: Matrix | None
    ):
        self.store = store
        self.candidate = Matrix(candidate.document)
        doc = candidate.document
        self.domain = doc["domain"]
        self.version = doc["version"]
        self.expected = store.current(self.domain)
        self.baseline = (
            store.get(self.domain, self.expected) if self.expected is not None else None
        )
        if baseline is not None:
            require(
                self.baseline and baseline.document == self.baseline.document, "Stale baseline"
            )
        require(self.expected is None or self.version > self.expected, "Increase the version")
        self.gates: list[Gate] = []
        self._tests: list[tuple[Record, object]] = []

    def require(self, *gates):  # type: (*Gate) -> Release
        require(
            all(
                g.metric in ("no_conflicts", "mutation", "coverage") and 0 <= g.minimum <= 1
                for g in gates
            ),
            "Invalid gate",
        )
        self.gates.extend(gates)
        return self

    def verify(self, tests=()):  # type: (Cases) -> Verification
        m = self.candidate
        m.publish()
        if self.baseline:
            self.baseline.diff(m)
        tests = list(tests)
        if m.verify_cases(tests):
            raise ValueError("Business expectations failed")
        suite = m.generate_tests().strengthen()
        suite.cases.extend(tests)
        coverage = 1 - len(suite.coverage()["uncovered"]) / len(m._rows)
        metrics: dict[str, float | None] = {"coverage": coverage, "no_conflicts": 1}
        if any(g.metric == "mutation" for g in self.gates):
            metrics["mutation"] = suite.mutations()["score"]
        failed = [
            g.metric
            for g in self.gates
            if (score := metrics[g.metric]) is None or score < g.minimum
        ]
        return {"ok": not failed, "failed": failed, "metrics": metrics}

    def submit(self, actor, reason, tests=()):  # type: (str, str, Cases) -> None
        # Pin the exact facts used by both verification passes, independent of caller edits.
        tests = [
            (self.candidate._wire(self.candidate._encode(facts)), expected)
            for facts, expected in tests
        ]
        require(self.verify(tests)["ok"], "Failed release gate")
        self.store.submit(self.candidate, actor, reason)
        self._tests = tests

    def shadow(self, records):  # type: (abc.Iterable[object]) -> list[Record]
        if self.baseline is None:
            raise ValueError("No baseline")
        return self.baseline.impact(self.candidate, records)

    def _check(self):  # type: () -> None
        require(self.store.current(self.domain) == self.expected, "Stale baseline")
        require(
            self.store.get(self.domain, self.version).document == self.candidate.document,
            "Candidate changed",
        )
        require(self.verify(self._tests)["ok"], "Failed release gate")

    def activate(self, actor, reason):  # type: (str, str) -> None
        self._check()
        self.store.activate(self.domain, self.version, actor, reason, expected=self.expected)

    def canary(self, subject, facts, percent):  # type: (str, object, int) -> Outcome
        if type(percent) is not int or not 0 <= percent <= 100 or self.baseline is None:
            raise ValueError("Invalid rollout")
        self._check()
        self.store.check_approval(self.domain, self.version)
        bucket = crc32(f"{self.domain}/{self.version}/{subject}".encode()) % 100
        decision: Outcome = (self.candidate if bucket < percent else self.baseline).decide(
            facts
        )
        return decision
