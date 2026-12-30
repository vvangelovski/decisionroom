"""Finite typed decision tables. Wire decimals and dates are strings."""

import collections.abc as abc
import json
from bisect import bisect_right
from collections.abc import Mapping
from dataclasses import asdict, dataclass, is_dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from math import prod
from operator import eq, ge, gt, le, lt, ne
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import analysis, batch, execution, reason, testing

    type _Snapshot = batch.Snapshot
    type _Compiled = execution.Compiled
    type _Document = Record
    type _Collected = tuple[str | int, ...]

    type _Partial = analysis.Partial
    type _Difference = analysis.Difference
    type _Analysis = reason.Analysis
    type _Session = reason.Session
    type _Suite = testing.Suite

else:
    # Preserve the original runtime annotations in the published signature index.
    _Document = dict
    _Collected = tuple

type Result = str | int | tuple[str | int, ...]
type Record = dict[str, Any]
type PathCost = tuple[int, int, tuple[int, ...]]
type Row = tuple[
    str,
    tuple[tuple[str, abc.Callable[[int, Any], bool], int | tuple[int, ...]], ...],
    str | int,
]


OPS = {"==": eq, "!=": ne, ">": gt, ">=": ge, "<": lt, "<=": le, "in": lambda x, y: x in y}
MODES = ("unique", "first", "collect", "sum", "min", "max", "count")


def require(ok: object, message: str) -> None:
    if not ok:
        raise ValueError(message)


def _same_result(actual: object, expected: object) -> bool:
    """Compare scalar outputs and ordered collect results without numeric coercion."""
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, tuple) and isinstance(expected, tuple):
        return len(actual) == len(expected) and all(
            _same_result(a, b) for a, b in zip(actual, expected, strict=True)
        )
    return actual == expected


def _sum_scores(values: abc.Iterable[str | int]) -> int:
    total = 0
    for value in values:
        if type(value) is not int:
            raise ValueError("Use integer scores for numeric aggregation")
        total += value
    return total


def dump(value: object) -> str:
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


@dataclass(frozen=True, slots=True)
class Field:
    kind: str
    low: int = 0
    high: int = 1
    choices: tuple[str, ...] = ()
    scale: int = 2

    @classmethod
    def build(cls, spec: Mapping[str, Any]) -> "Field":
        k = spec["type"]
        keys = {"type"}
        if k == "boolean":
            field = cls(k)
        elif k == "category":
            keys.add("choices")
            c = spec["choices"]
            require(
                type(c) is list
                and 0 < len(c) <= 1024
                and all(type(v) is str and v for v in c)
                and len(set(c)) == len(c),
                "Supply distinct category names",
            )
            field = cls(k, 0, len(c) - 1, tuple(c))
        else:
            require(k in ("integer", "decimal", "date"), "Unknown field type")
            keys.update(("min", "max"))
            if k == "decimal":
                keys.add("scale")
            scale = spec.get("scale", 2)
            require(type(scale) is int and 0 <= scale <= 9, "Invalid decimal scale")
            tmp = cls(k, scale=scale)
            lo, hi = (tmp.number(spec[x]) for x in ("min", "max"))
            require(lo <= hi, "Reversed bounds")
            field = cls(k, lo, hi, scale=scale)
        require(set(spec) == keys, "Check field attributes")
        return field

    def number(self, x: Any) -> int:
        match self.kind:
            case "category":
                return self.choices.index(x)
            case "boolean":
                require(type(x) is bool, "Expected boolean")
                return int(x)
            case "integer":
                if type(x) is not int:
                    raise ValueError("Expected integer")
                return x
            case "date":
                if type(x) is str:
                    day = date.fromisoformat(x)
                    require(day.isoformat() == x, "Use YYYY-MM-DD")
                    return day.toordinal()
                if type(x) is not date:
                    raise ValueError("Expected date")
                return x.toordinal()
            case "decimal":
                require(type(x) in (str, Decimal), "Use Decimal or a decimal string")
                try:
                    d = Decimal(x)
                except InvalidOperation as e:
                    raise ValueError("Invalid decimal") from e
                exponent = d.as_tuple().exponent
                require(
                    d.is_finite()
                    and isinstance(exponent, int)
                    and -self.scale <= exponent
                    and d.adjusted() < 18,
                    "Invalid precision or scale",
                )
                numerator, denominator = d.as_integer_ratio()
                factor: int = 10**self.scale
                return numerator * factor // denominator
        raise ValueError("Unknown field type")

    def encode(self, x: Any) -> int:
        n = self.number(x)
        require(self.low <= n <= self.high, "Value outside domain")
        return n

    def wire(self, n: int) -> str | int:
        match self.kind:
            case "category":
                return self.choices[n]
            case "boolean":
                return bool(n)
            case "date":
                return date.fromordinal(n).isoformat()
            case "decimal":
                s = str(abs(n)).zfill(self.scale + 1)
                return ("-" if n < 0 else "") + (
                    s[: -self.scale] + "." + s[-self.scale :] if self.scale else s
                )
            case _:
                return n


@dataclass(frozen=True, slots=True)
class Outcome:
    value: str | int | _Collected
    matches: tuple[str, ...]
    selected: tuple[str, ...]
    _receipt: str

    @property
    def evidence(self):  # type: () -> Record
        data: Record = json.loads(self._receipt)
        return data

    def explain(self):  # type: () -> str
        return f"Matched {', '.join(self.matches)}. Applied {', '.join(self.selected)} → {self.value}"

    def _context(self):  # type: () -> tuple[Matrix, Record]
        receipt = self.evidence
        return Matrix(receipt["policy"]), receipt["facts"]

    def replay(self):  # type: () -> Outcome
        return self._context()[0].replay(self.evidence)

    def why(self):  # type: () -> str
        return self.explain()

    def why_not(self, target):  # type: (object) -> list[Record]
        m, f = self._context()
        x = m._encode(f)
        return [
            {
                "rule": name,
                "failed": [k for k, op, v in tests if not op(x[k], v)],
                "selected": name in self.selected,
            }
            for name, tests, v in m._rows
            if _same_result(v, target)
        ]

    def how_to(self, target, **options):  # type: (object, **Any) -> list[Record]
        m, f = self._context()
        return m.alternatives(f, target, **options)

    @property
    def minimal_evidence(self):  # type: () -> Record
        from .reason import minimum

        return minimum(*self._context())

    @property
    def relevant_facts(self):  # type: () -> tuple[str, ...]
        return tuple(self.minimal_evidence)

    @property
    def irrelevant_facts(self):  # type: () -> tuple[str, ...]
        return tuple(k for k in self.evidence["facts"] if k not in self.relevant_facts)


class Matrix:
    """All tests in one row are conjunctive. Rows are evaluated in document order."""

    def __init__(self, document: _Document) -> None:
        self._json = dump(document)
        doc = json.loads(self._json)
        require(
            set(doc) == {"domain", "version", "mode", "fields", "rules"}, "Check document keys"
        )
        require(
            type(doc["domain"]) is str
            and doc["domain"].strip()
            and type(doc["version"]) is int
            and doc["version"] > 0,
            "Invalid domain or version",
        )
        self._mode = doc["mode"]
        require(self._mode in MODES, "Unknown hit policy")
        require(
            type(doc["fields"]) is dict and 1 <= len(doc["fields"]) <= 64,
            "Expected 1–64 fields",
        )
        self._fields = {k: Field.build(v) for k, v in doc["fields"].items()}
        require(all(k.isidentifier() for k in self._fields), "Invalid field name")
        cuts = {k: {f.low} for k, f in self._fields.items()}
        names = set()
        rows: list[Row] = []
        require(
            type(doc["rules"]) is list and 1 <= len(doc["rules"]) <= 256, "Expected 1–256 rows"
        )
        for r in doc["rules"]:
            require(
                set(r) == {"name", "when", "then"} and type(r["when"]) is list, "Invalid row"
            )
            name = r["name"]
            require(
                type(name) is str and name.strip() and name not in names,
                "Missing or duplicate rule name",
            )
            names.add(name)
            value = r["then"]
            require(
                type(value) in (str, int)
                and (self._mode not in ("sum", "min", "max") or type(value) is int),
                "Use integer scores for numeric aggregation",
            )
            tests = []
            for test in r["when"]:
                require(type(test) is list and len(test) == 3, "Use [field, operator, value]")
                k, op, v = test
                require(k in self._fields and op in OPS, "Unknown field or operator")
                f = self._fields[k]
                require(
                    f.kind not in ("boolean", "category") or op in ("==", "!=", "in"),
                    "Unordered field",
                )
                if op == "in":
                    require(type(v) is list and v, "Empty membership")
                    values = tuple(map(f.encode, v))
                else:
                    values = (f.encode(v),)
                for n in values:
                    cuts[k].add(n)
                    if n < f.high:
                        cuts[k].add(n + 1)
                tests.append((k, OPS[op], values if op == "in" else values[0]))
            rows.append((name, tuple(tests), value))
        self._rows = tuple(rows)
        self._cuts = tuple(tuple(sorted(v)) for v in cuts.values())

        self._index = []
        self._full = (1 << len(rows)) - 1
        for (name, field), edges in zip(self._fields.items(), self._cuts, strict=True):
            indexed = [
                (1 << i, op, v)
                for i, (_, conditions, _) in enumerate(rows)
                for k, op, v in conditions
                if k == name
            ]
            require(len(edges) * len(indexed) <= 500000, "Field index budget exceeded")
            masks = []
            for n in edges:
                mask = self._full
                for bit, op, v in indexed:
                    if not op(n, v):
                        mask &= ~bit
                masks.append(mask)
            self._index.append((name, field, edges, masks))

    @property
    def document(self):  # type: () -> Record
        data: Record = json.loads(self._json)
        return data

    def _encode(self, facts: Any) -> dict[str, int]:
        if type(facts) is not dict and is_dataclass(facts) and not isinstance(facts, type):
            facts = asdict(facts)
        require(
            isinstance(facts, Mapping) and facts.keys() == self._fields.keys(),
            "Expected fields " + ", ".join(self._fields),
        )
        numbers = {}
        for k, f in self._fields.items():
            try:
                numbers[k] = f.encode(facts[k])
            except ValueError as e:
                raise ValueError(f"{k} · {e}") from e
        return numbers

    def _wire(self, x: Mapping[str, int]) -> dict[str, Any]:
        return {k: f.wire(x[k]) for k, f in self._fields.items()}

    def _hits(self, x):  # type: (Mapping[str, int]) -> list[Row]
        return [r for r in self._rows if all(op(x[k], v) for k, op, v in r[1])]

    def _states(self, limit, original=None, locked=()):
        # type: (int, Mapping[str, int] | None, abc.Container[str]) -> tuple[dict[int, PathCost], int]
        """Merge equivalent prefixes. Preserve the cheapest witness per residual mask."""
        states: dict[int, PathCost] = {self._full: (0, 0, ())}
        visited = 1
        work = 0
        suffix = [self._full]
        for _, _, _, masks in reversed(self._index):
            always = suffix[-1]
            for mask in masks:
                always &= mask
            suffix.append(always)
        for i, (k, f, edges, masks) in enumerate(self._index):
            nxt: dict[int, PathCost] = {}
            options: dict[int, tuple[int, int, int]] = {}
            old = original[k] if original is not None else f.low
            for j, (lo, m) in enumerate(zip(edges, masks, strict=True)):
                hi = edges[j + 1] - 1 if j + 1 < len(edges) else f.high
                n = min(max(old, lo), hi)
                if k in locked and n != old:
                    continue
                dist = int(n != old) if f.kind in ("boolean", "category") else abs(n - old)
                opt = (int(n != old), dist, n)
                if m not in options or opt < options[m]:
                    options[m] = opt
            work += len(states) * len(options)
            require(work <= 5000000, "Symbolic transition budget exceeded")
            for previous, (count, cost, path) in states.items():
                for m, (delta, d, n) in options.items():
                    active = previous & m
                    if self._mode == "first":
                        certain = active & suffix[-i - 2]
                        if certain:
                            active &= ((certain & -certain) << 1) - 1
                    value = count + delta, cost + d, (*path, n)
                    if active not in nxt or value < nxt[active]:
                        nxt[active] = value
                    require(visited + len(nxt) <= limit, "Symbolic state budget exceeded")
            states = nxt
            visited += len(states)
        return states, visited

    def check(self, limit=50000):  # type: (int) -> Record
        states, visited = self._states(limit)
        seen = 0
        issues = {}
        for mask, (_, _, path) in states.items():
            kind = (
                "gap"
                if not mask
                else "overlap"
                if self._mode == "unique" and mask.bit_count() > 1
                else None
            )
            if kind and kind not in issues:
                x = dict(zip(self._fields, path, strict=True))
                issues[kind] = {
                    "kind": kind,
                    "facts": self._wire(x),
                    "rules": [r[0] for r in self._hits(x)],
                }
            seen |= mask & -mask if self._mode == "first" else mask
        return {
            "cells": prod(map(len, self._cuts)),
            "states": visited,
            "issues": list(issues.values()),
            "unreachable": [r[0] for i, r in enumerate(self._rows) if not seen & (1 << i)],
        }

    def nearest(self, facts, target, *, locked=(), limit=50000):
        # type: (object, object, abc.Iterable[str], int) -> Record | None
        old = self._encode(facts)
        locked = set(locked)
        require(locked <= self._fields.keys(), "Unknown locked field")
        states, _ = self._states(limit, old, locked)
        best = min(
            (
                p
                for mask, p in states.items()
                if mask
                and (self._mode != "unique" or mask.bit_count() == 1)
                and _same_result(self._value(mask), target)
            ),
            default=None,
        )
        if best is None:
            return None
        n, cost, path = best
        result = self._wire(dict(zip(self._fields, path, strict=True)))
        before = self._wire(old)
        return {
            "facts": result,
            "changed": {k: [before[k], v] for k, v in result.items() if v != before[k]},
            "count": n,
            "distance": cost,
            "receipt": self.decide(result).evidence,
        }

    def boundaries(self, facts):  # type: (object) -> abc.Iterator[Record]
        """Probe edges on one axis at a time, plus a witness per terminal state."""
        x = self._encode(facts)
        found = {tuple(x.values())}
        for k, f, edges, _ in self._index:
            for v in (*edges, f.high):
                for n in (v - 1, v, v + 1):
                    if f.low <= n <= f.high:
                        found.add(tuple((x | {k: n}).values()))
        states, _ = self._states(50000)
        found.update(path for _, _, path in states.values())
        for row in sorted(found):
            yield self._wire(dict(zip(self._fields, row, strict=True)))

    def verify_cases(self, cases):  # type: (abc.Iterable[tuple[object, object]]) -> list[Record]
        failures = []
        for i, (facts, want) in enumerate(cases):
            try:
                actual = self.evaluate(facts)
            except ValueError as e:
                failures.append({"index": i, "error": str(e)})
                continue
            if not _same_result(actual, want):
                failures.append({"index": i, "expected": want, "actual": actual})
        return failures

    def batch(self, records):  # type: (abc.Iterable[object]) -> abc.Iterator[Result]
        return map(self.evaluate, records)

    def prepare(self, records):  # type: (abc.Iterable[object]) -> _Snapshot
        from .batch import Snapshot

        return Snapshot(self, records)

    def publish(self) -> "Matrix":
        report = self.check()
        require(not report["issues"], str(report["issues"]))
        return self

    def _run(self, x):  # type: (Mapping[str, int]) -> tuple[Result, tuple[str, ...]]
        hits = self._hits(x)
        require(hits, "No match")
        mode = self._mode
        require(mode != "unique" or len(hits) == 1, "Multiple matches")
        values = tuple(r[2] for r in hits)
        value: Result
        match mode:
            case "unique" | "first":
                value = values[0]
            case "collect":
                value = values
            case "count":
                value = len(values)
            case "sum":
                value = _sum_scores(values)
            case "min":
                value = min(values)
            case "max":
                value = max(values)
        return value, tuple(r[0] for r in hits)

    def _mask(self, x):  # type: (Mapping[str, int]) -> int
        mask = self._full
        for k, _, edges, masks in self._index:
            mask &= masks[bisect_right(edges, x[k]) - 1]
        return mask

    def _value(self, mask):  # type: (int) -> Result
        if not mask:
            raise ValueError("No match")
        mode = self._mode
        if mode == "first":
            return self._rows[(mask & -mask).bit_length() - 1][2]
        if mode == "unique":
            if mask & (mask - 1):
                raise ValueError("Multiple matches")
            return self._rows[mask.bit_length() - 1][2]
        if mode == "count":
            return mask.bit_count()
        values = []
        while mask:
            bit = mask & -mask
            values.append(self._rows[bit.bit_length() - 1][2])
            mask -= bit
        if mode == "sum":
            return _sum_scores(values)
        if mode == "min":
            return min(values)
        if mode == "max":
            return max(values)
        return tuple(values)

    def evaluate(self, facts):  # type: (object) -> Result
        if type(facts) is not dict or len(facts) != len(self._index):
            return self._value(self._mask(self._encode(facts)))
        mask = self._full
        for k, field, edges, masks in self._index:
            try:
                n = field.encode(facts[k])
            except (KeyError, ValueError) as e:
                raise ValueError(f"{k} · {e}") from e
            mask &= masks[bisect_right(edges, n) - 1]
        return self._value(mask)

    def comparator(self, candidate):
        # type: (Matrix) -> abc.Callable[[object], tuple[Result, Result]]
        """Compile a reusable comparison. Both versions see the same validated facts."""
        require(self._fields == candidate._fields, "Incompatible schemas")
        paired = tuple(
            (k, f, e, m, e2, m2)
            for (k, f, e, m), (_, _, e2, m2) in zip(self._index, candidate._index, strict=True)
        )

        def compare(facts):  # type: (object) -> tuple[Result, Result]
            if type(facts) is not dict or len(facts) != len(paired):
                x = self._encode(facts)
                return self._value(self._mask(x)), candidate._value(candidate._mask(x))
            a, b = self._full, candidate._full
            for k, f, e, m, e2, m2 in paired:
                try:
                    n = f.encode(facts[k])
                except (KeyError, ValueError) as exc:
                    raise ValueError(f"{k} · {exc}") from exc
                a &= m[bisect_right(e, n) - 1]
                b &= m2[bisect_right(e2, n) - 1]
            return self._value(a), candidate._value(b)

        return compare

    def compare(self, candidate, facts):  # type: (Matrix, object) -> tuple[Result, Result]
        return self.comparator(candidate)(facts)

    def impact(self, candidate, records):  # type: (Matrix, abc.Iterable[object]) -> list[Record]
        changes = []
        compare = self.comparator(candidate)
        for i, facts in enumerate(records):
            before, after = compare(facts)
            if before != after:
                changes.append({"index": i, "before": before, "after": after})
        return changes

    def decide(self, facts):  # type: (object) -> Outcome
        x = self._encode(facts)
        value, hits = self._run(x)
        chosen = hits[:1] if self._mode == "first" else hits
        receipt = dump(
            {
                "format": 2,
                "policy": self.document,
                "facts": self._wire(x),
                "matches": hits,
                "selected": chosen,
                "value": value,
            }
        )
        return Outcome(value, hits, chosen, receipt)

    def replay(self, evidence):  # type: (Record) -> Outcome
        require(
            isinstance(evidence, dict) and "facts" in evidence, "Expected receipt with facts"
        )
        try:
            result = self.decide(evidence["facts"])
            received = dump(evidence)
        except (TypeError, KeyError) as exc:
            raise ValueError("Invalid receipt content") from exc
        require(result._receipt == received, "Receipt differs from pinned policy or result")
        return result

    def partial(self, facts, *, limit=50000):  # type: (Mapping[str, object], int) -> _Partial
        from .analysis import partial

        return partial(self, facts, limit)

    def diff(self, candidate, *, limit=50000):  # type: (Matrix, int) -> _Difference
        from .analysis import difference

        return difference(self, candidate, limit)

    def alternatives(
        self, facts, target, *, locked=(), costs=None, directions=None, count=3, limit=50000
    ):
        # type: (object, object, abc.Iterable[str], Mapping[str, int] | None, Mapping[str, str] | None, int, int) -> list[Record]
        from .analysis import alternatives

        return alternatives(
            self, facts, target, locked, costs or {}, directions or {}, count, limit
        )

    def generate_tests(self, seed=None):  # type: (object) -> _Suite
        from .testing import Suite

        return Suite(self, seed)

    def compiled(self):  # type: () -> _Compiled
        from .execution import Compiled

        return Compiled(self)

    @property
    def capabilities(self):  # type: () -> frozenset[str]
        return frozenset(
            {"evaluate", "symbolic", "partial", "diff", "explain", "compile", "session"}
        )

    def analyze(self, limit=50000):  # type: (int) -> _Analysis
        from .reason import Analysis

        return Analysis(self, limit)

    def session(self, facts):  # type: (object) -> _Session
        from .reason import Session

        return Session(self, facts)

    def questionnaire(self, known_facts, question_costs=None):
        # type: (Mapping[str, object], Mapping[str, int] | None) -> tuple[str, ...]
        from .reason import questions

        return questions(self, known_facts, question_costs or {})
