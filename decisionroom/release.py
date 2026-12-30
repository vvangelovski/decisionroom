"""Policy review gates, shadow comparison and deterministic rollout."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Protocol
from zlib import crc32

from .matrix import Matrix, require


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


def instant(value):
    require(
        isinstance(value, datetime) and value.utcoffset() is not None,
        "Expected timezone-aware instant",
    )
    return value.astimezone(UTC).isoformat(timespec="microseconds")


@dataclass(frozen=True)
class Gate:
    metric: str
    minimum: float


def no_new_conflicts():
    return Gate("no_conflicts", 1)


def coverage_at_least(fraction):
    return Gate("coverage", fraction)


def mutation_score_at_least(fraction):
    return Gate("mutation", fraction)


class Release:
    def __init__(self, store: Store, candidate: Matrix, baseline=None):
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
        self._tests: list[tuple[dict, object]] = []

    def require(self, *gates):
        require(
            all(
                g.metric in ("no_conflicts", "mutation", "coverage") and 0 <= g.minimum <= 1
                for g in gates
            ),
            "Invalid gate",
        )
        self.gates.extend(gates)
        return self

    def verify(self, tests=()):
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
        metrics = {"coverage": coverage, "no_conflicts": 1}
        if any(g.metric == "mutation" for g in self.gates):
            metrics["mutation"] = suite.mutations()["score"]
        failed = [
            g.metric
            for g in self.gates
            if metrics[g.metric] is None or metrics[g.metric] < g.minimum
        ]
        return {"ok": not failed, "failed": failed, "metrics": metrics}

    def submit(self, actor, reason, tests=()):
        # Pin the exact facts used by both verification passes, independent of caller edits.
        tests = [
            (self.candidate._wire(self.candidate._encode(facts)), expected)
            for facts, expected in tests
        ]
        require(self.verify(tests)["ok"], "Failed release gate")
        self.store.submit(self.candidate, actor, reason)
        self._tests = tests

    def shadow(self, records):
        require(self.baseline is not None, "No baseline")
        return self.baseline.impact(self.candidate, records)

    def _check(self):
        require(self.store.current(self.domain) == self.expected, "Stale baseline")
        require(
            self.store.get(self.domain, self.version).document == self.candidate.document,
            "Candidate changed",
        )
        require(self.verify(self._tests)["ok"], "Failed release gate")

    def activate(self, actor, reason):
        self._check()
        self.store.activate(self.domain, self.version, actor, reason, expected=self.expected)

    def canary(self, subject, facts, percent):
        require(
            type(percent) is int and 0 <= percent <= 100 and self.baseline is not None,
            "Invalid rollout",
        )
        self._check()
        self.store.check_approval(self.domain, self.version)
        bucket = crc32(f"{self.domain}/{self.version}/{subject}".encode()) % 100
        return (self.candidate if bucket < percent else self.baseline).decide(facts)
