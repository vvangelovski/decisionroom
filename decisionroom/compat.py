"""Preserve one public contract on every supported Python."""

import builtins
from collections.abc import Mapping
from enum import Enum
from types import MappingProxyType


class _Marker(Enum):
    MISSING = "MISSING"

    def __repr__(self) -> str:
        return "MISSING"


MISSING = builtins.sentinel("MISSING") if hasattr(builtins, "sentinel") else _Marker.MISSING


def frozen[K, V](items: Mapping[K, V]) -> Mapping[K, V]:
    constructor = getattr(builtins, "frozendict", None)
    result: Mapping[K, V] = constructor(items) if constructor else MappingProxyType(dict(items))
    return result
