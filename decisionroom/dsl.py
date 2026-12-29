"""Typed field references. Create policies without executing user expressions."""

from copy import deepcopy
from dataclasses import dataclass, fields, is_dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any, Literal, Self, get_args, get_origin, get_type_hints

from .matrix import Matrix


def literal(value: object) -> object:
    return str(value) if isinstance(value, (date, Decimal)) else value


@dataclass(frozen=True)
class Test:
    key: str
    op: str
    value: object

    def __bool__(self) -> bool:
        raise TypeError("Pass tests as separate arguments")


@dataclass(frozen=True)
class Column[T]:
    name: str
    spec: dict[str, Any]

    def is_(self, value: T) -> Test:
        return Test(self.name, "==", literal(value))

    def is_not(self, value: T) -> Test:
        return Test(self.name, "!=", literal(value))

    def one_of(self, *values: T) -> Test:
        return Test(self.name, "in", [literal(v) for v in values])


class Ordered[T](Column[T]):
    def __ge__(self, value: T) -> Test:
        return Test(self.name, ">=", literal(value))

    def __gt__(self, value: T) -> Test:
        return Test(self.name, ">", literal(value))

    def __le__(self, value: T) -> Test:
        return Test(self.name, "<=", literal(value))

    def __lt__(self, value: T) -> Test:
        return Test(self.name, "<", literal(value))


def integer(name: str, low: int, high: int) -> Ordered[int]:
    return Ordered(name, {"type": "integer", "min": low, "max": high})


def money(name: str, low: Decimal, high: Decimal, scale: int = 2) -> Ordered[Decimal]:
    return Ordered(name, {"type": "decimal", "min": str(low), "max": str(high), "scale": scale})


def calendar(name: str, low: date, high: date) -> Ordered[date]:
    return Ordered(name, {"type": "date", "min": str(low), "max": str(high)})


def category(name: str, *choices: str) -> Column[str]:
    return Column(name, {"type": "category", "choices": list(choices)})


def boolean(name: str) -> Column[bool]:
    return Column(name, {"type": "boolean"})


class Rules:
    def __init__(self, domain: str, version: int, *columns: Column[Any], mode: str = "first"):
        self.columns = {c.name: c for c in columns}
        fields = {c.name: c.spec for c in columns}
        if len(fields) != len(columns):
            raise ValueError("Duplicate column")
        self._doc: dict[str, Any] = {
            "domain": domain,
            "version": version,
            "fields": fields,
            "mode": mode,
            "rules": [],
        }

    def when(self, name: str, *tests: Test, then: str | int) -> Self:
        if not all(isinstance(t, Test) for t in tests):
            raise TypeError("Pass conditions separately and use is_ for equality")
        self._doc["rules"].append(
            {"name": name, "when": [[t.key, t.op, t.value] for t in tests], "then": then}
        )
        return self

    @classmethod
    def for_model(
        cls,
        model: type[Any],
        *,
        version: int = 1,
        domain: str | None = None,
        mode: str = "first",
    ) -> Self:
        return cls(domain or model.__name__, version, *infer(model).values(), mode=mode)

    def include(self, library: "Rules", *, prefix: str = "") -> Self:
        if library is self:
            raise ValueError("Cannot include self")
        for k, spec in library._doc["fields"].items():
            if self._doc["fields"].get(k) != spec:
                raise ValueError(f"Incompatible column {k}")
        for row in deepcopy(library._doc["rules"]):
            row["name"] = prefix + row["name"]
            self._doc["rules"].append(row)
        return self

    def build(self) -> Matrix:
        return Matrix(self._doc).publish()


@dataclass(frozen=True)
class Bounds:
    low: int | date | Decimal
    high: int | date | Decimal
    scale: int = 2


def infer(model: type[Any]) -> dict[str, Column[Any]]:
    """Resolve annotations only on trusted application dataclasses."""
    if not is_dataclass(model):
        raise TypeError("Expected a dataclass")
    hints = get_type_hints(model, include_extras=True)
    result: dict[str, Column[Any]] = {}
    for item in fields(model):
        k = item.name
        t = hints[k]
        extra: tuple[Any, ...] = ()
        if get_origin(t) is Annotated:
            t, *meta = get_args(t)
            extra = tuple(meta)
        bounds = next((v for v in extra if isinstance(v, Bounds)), None)
        if t is bool:
            result[k] = boolean(k)
        elif get_origin(t) is Literal and all(isinstance(x, str) for x in get_args(t)):
            result[k] = category(k, *get_args(t))
        elif isinstance(t, type) and issubclass(t, StrEnum):
            result[k] = category(k, *(x.value for x in t))
        elif t in (date, Decimal, int):
            if bounds is None:
                if t is int:
                    bounds = Bounds(-(2**63), 2**63 - 1)
                elif t is date:
                    bounds = Bounds(date.min, date.max)
                else:
                    bounds = Bounds(
                        Decimal("-999999999999999999.99"), Decimal("999999999999999999.99")
                    )
            if type(bounds.low) is not t or type(bounds.high) is not t:
                raise TypeError(f"Wrong bounds for {k}")
            spec = {
                "type": {int: "integer", date: "date", Decimal: "decimal"}[t],
                "min": literal(bounds.low),
                "max": literal(bounds.high),
            }
            if t is Decimal:
                spec["scale"] = bounds.scale
            result[k] = Ordered(k, spec)
        else:
            raise TypeError(f"Unsupported field {k}. Use a bounded type or string Literal.")
    return result
