"""Preserve one public contract on every supported Python."""

import builtins
from enum import Enum
from types import MappingProxyType


class _Marker(Enum):
    MISSING = "MISSING"

    def __repr__(self):
        return "MISSING"


MISSING = builtins.sentinel("MISSING") if hasattr(builtins, "sentinel") else _Marker.MISSING


def frozen(items):
    constructor = getattr(builtins, "frozendict", None)
    return constructor(items) if constructor else MappingProxyType(dict(items))
