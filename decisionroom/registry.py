"""Append-only local policy registry with explicit, caller-supplied identity."""

import collections.abc as abc
import json
import os
import sqlite3
from datetime import UTC, date, datetime

from .matrix import Matrix, Outcome, Record, dump, require
from .release import Release, instant

type Database = str | bytes | os.PathLike[str] | os.PathLike[bytes]
type Clock = abc.Callable[[], datetime]
type Period = tuple[date, date | None, int]


def _check_domain(domain: str) -> None:
    # SQLite TEXT affinity can otherwise resolve integer 1 as domain "1".
    require(type(domain) is str and domain.strip(), "Expected nonblank domain")


class Registry:
    def __init__(self, path, *, reviewers, operators, quorum=1, clock=None):
        # type: (Database, abc.Iterable[str], abc.Iterable[str], int, Clock | None) -> None
        self.clock = clock or (lambda: datetime.now(UTC))
        self.reviewers = frozenset(reviewers)
        self.operators = frozenset(operators)
        self.quorum = quorum
        require(type(quorum) is int and 1 <= quorum <= len(self.reviewers), "Invalid quorum")
        self.db = sqlite3.connect(path, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA recursive_triggers=ON;
        CREATE TABLE IF NOT EXISTS events(
        id INTEGER PRIMARY KEY, domain TEXT NOT NULL, version INTEGER NOT NULL,
        action TEXT NOT NULL, actor TEXT NOT NULL, reason TEXT NOT NULL,
        body TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE UNIQUE INDEX IF NOT EXISTS versions ON events(domain,version) WHERE action='submit';
        CREATE UNIQUE INDEX IF NOT EXISTS votes ON events(domain,version,actor) WHERE action='approve';
        CREATE TRIGGER IF NOT EXISTS immutable BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'immutable'); END;
        CREATE TRIGGER IF NOT EXISTS retained BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'immutable'); END;
        """)

    def close(self):  # type: () -> None
        self.db.close()

    def _log(
        self,
        domain: str,
        version: int,
        action: str,
        actor: str,
        reason: str,
        body: str | None = None,
    ) -> None:
        require(
            type(actor) is str and actor.strip() and reason.strip(), "Actor and reason required"
        )
        self.db.execute(
            "INSERT INTO events(domain,version,action,actor,reason,body,created) VALUES(?,?,?,?,?,?,?)",
            (domain, version, action, actor, reason, body, instant(self.clock())),
        )

    def history(self, domain):  # type: (str) -> list[Record]
        _check_domain(domain)
        events: list[Record] = [
            dict(r)
            for r in self.db.execute(
                "SELECT id,version,action,actor,reason,created FROM events WHERE domain=? ORDER BY id",
                (domain,),
            )
        ]

        return events

    def current(self, domain):  # type: (str) -> int | None
        _check_domain(domain)
        row = self.db.execute(
            "SELECT version FROM events WHERE domain=? AND action IN ('activate','rollback') ORDER BY id DESC LIMIT 1",
            (domain,),
        ).fetchone()
        active: int | None = row[0] if row else None
        return active

    def _submission(self, domain: str, version: int | None) -> sqlite3.Row:
        _check_domain(domain)
        require(type(version) is int and version > 0, "Expected version number")
        row = self.db.execute(
            "SELECT actor,body FROM events WHERE domain=? AND version=? AND action='submit'",
            (domain, version),
        ).fetchone()
        if not row:
            raise KeyError((domain, version))
        submission: sqlite3.Row = row
        return submission

    def get(self, domain, version=None):  # type: (str, int | None) -> Matrix
        if version is None:
            version = self.current(domain)
        return Matrix(json.loads(self._submission(domain, version)["body"])).publish()

    def submit(self, matrix, actor, reason):  # type: (Matrix, str, str) -> None
        doc = matrix.publish().document
        d, v = doc["domain"], doc["version"]
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            require(
                v > max((e["version"] for e in self.history(d)), default=0),
                "Version must increase",
            )
            self._log(d, v, "submit", actor, reason, dump(doc))

    def approve(self, domain, version, actor, reason):  # type: (str, int, str, str) -> None
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if (
                actor not in self.reviewers
                or actor == self._submission(domain, version)["actor"]
            ):
                raise PermissionError("Independent reviewer required")
            require(
                not any(
                    e["actor"] == actor and e["action"] == "approve" and e["version"] == version
                    for e in self.history(domain)
                ),
                "Duplicate approval",
            )
            self._log(domain, version, "approve", actor, reason)

    def activate(self, domain, version, actor, reason, *, expected, rollback=False):
        # type: (str, int, str, str, int | None, bool) -> None
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if actor not in self.operators:
                raise PermissionError("Operator required")
            self._submission(domain, version)
            require(type(rollback) is bool, "Expected Boolean rollback")
            require(
                expected is None or (type(expected) is int and expected > 0),
                "Expected positive active version or None",
            )
            active = self.current(domain)
            require(active == expected and active != version, "Stale or unchanged version")
            events = [e for e in self.history(domain) if e["version"] == version]
            self.check_approval(domain, version)
            if rollback:
                require(
                    active is not None
                    and version < active
                    and any(e["action"] == "activate" for e in events),
                    "Rollback requires a previous release",
                )
            else:
                require(active is None or version > active, "Use rollback for older releases")
            self._log(domain, version, "rollback" if rollback else "activate", actor, reason)

    def check_approval(self, domain, version):  # type: (str, int) -> None
        self._submission(domain, version)
        events = [e for e in self.history(domain) if e["version"] == version]
        require(not any(e["action"] == "retire" for e in events), "Retired version")
        votes = {e["actor"] for e in events if e["action"] == "approve"}
        require(len(votes & self.reviewers) >= self.quorum, "Missing approvals")

    def propose(self, candidate, baseline=None):  # type: (Matrix, Matrix | None) -> Release
        return Release(self, candidate, baseline)

    def retire(self, domain, version, actor, reason):  # type: (str, int, str, str) -> None
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if actor not in self.operators:
                raise PermissionError("Operator required")
            self._submission(domain, version)
            require(self.current(domain) != version, "Replace active version before retirement")
            require(
                not any(
                    e["action"] == "retire" and e["version"] == version
                    for e in self.history(domain)
                ),
                "Already retired",
            )
            self._log(domain, version, "retire", actor, reason)

    def _periods(self, domain: str, cutoff: str) -> list[Period]:
        _check_domain(domain)
        records = self.db.execute(
            "SELECT * FROM events WHERE domain=? AND action IN ('schedule','retire') AND created<=? ORDER BY id",
            (domain, cutoff),
        )
        periods: list[Period] = []
        for r in records:
            if r["action"] == "retire":
                periods = [p for p in periods if p[2] != r["version"]]
            else:
                d = json.loads(r["body"])
                periods.append(
                    (
                        date.fromisoformat(d["start"]),
                        date.fromisoformat(d["end"]) if d["end"] else None,
                        r["version"],
                    )
                )
        return periods

    def schedule(self, domain, version, actor, reason, *, start, end=None, replace=False):
        # type: (str, int, str, str, date, date | None, bool) -> None
        require(
            type(start) is date and (end is None or (type(end) is date and end > start)),
            "Invalid half-open interval",
        )
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if actor not in self.operators:
                raise PermissionError("Operator required")
            self.check_approval(domain, version)
            require(type(replace) is bool, "Expected Boolean replace")
            overlaps = [
                (a, b, v)
                for a, b, v in self._periods(domain, instant(self.clock()))
                if (b is None or start < b) and (end is None or a < end)
            ]
            require(not overlaps or replace, "Overlapping schedule")
            self._log(
                domain,
                version,
                "schedule",
                actor,
                reason,
                dump(
                    {
                        "start": start.isoformat(),
                        "end": end.isoformat() if end else None,
                        "replaces": [v for _, _, v in overlaps],
                    }
                ),
            )

    def resolve(self, domain, *, effective_on, known_at=None):
        # type: (str, date, datetime | None) -> Matrix
        require(type(effective_on) is date, "Expected date")
        cutoff = instant(known_at if known_at is not None else self.clock())
        for a, b, v in reversed(self._periods(domain, cutoff)):
            if a <= effective_on and (b is None or effective_on < b):
                return self.get(domain, v)
        raise LookupError("No scheduled policy for these dates")

    def simulate(self, domain, records, *, known_at=None):
        # type: (str, abc.Iterable[tuple[date, object]], datetime | None) -> list[Outcome]
        decisions: list[Outcome] = [
            self.resolve(domain, effective_on=day, known_at=known_at).decide(facts)
            for day, facts in records
        ]
        return decisions
