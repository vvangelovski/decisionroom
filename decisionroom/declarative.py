"""Class syntax lowers to the same typed builder as the functional API."""

from dataclasses import dataclass
from typing import Any, Self

from .dsl import Column, Rules, Test
from .matrix import Matrix


@dataclass(frozen=True)
class Clause:
    tests: tuple[Test, ...]
    value: str | int


def rule(*tests: Test, then: str | int) -> Clause:
    return Clause(tests, then)


def otherwise(value: str | int) -> Clause:
    return Clause((), value)


class DecisionTable:
    @classmethod
    def build(
        cls: type[Self], *, version: int = 1, domain: str | None = None, mode: str = "first"
    ) -> Matrix:
        attrs: dict[str, Any] = {}
        for base in reversed(cls.__mro__):
            attrs.update(vars(base))
        builder = Rules(
            domain or cls.__name__,
            version,
            *(v for v in attrs.values() if isinstance(v, Column)),
            mode=mode,
        )
        for key, val in attrs.items():
            if isinstance(val, Clause):
                builder.when(key, *val.tests, then=val.value)
        return builder.build()
