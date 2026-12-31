"""Ordered decisions with named, validated intermediate facts."""

from collections.abc import Mapping

from .compat import frozen
from .matrix import Field, Matrix, Outcome, require

type Trace = Mapping[str, Outcome]


class Pipeline:
    def __init__(self, **steps):  # type: (**Matrix) -> None
        require(bool(steps), "Empty pipeline")
        self.steps = frozen(
            {key: Matrix(table.document).publish() for key, table in steps.items()}
        )
        external: dict[str, Field] = {}
        seen: set[str] = set()
        for name, table in self.steps.items():
            for key, field in table._fields.items():
                if key in self.steps:
                    require(key in seen, "Forward reference or cycle")
                    source = self.steps[key]
                    require(
                        source._mode in ("first", "unique", "min", "max"),
                        "Use scalar routed steps",
                    )
                    for _, _, value in source._rows:
                        field.encode(value)
                else:
                    require(
                        external.setdefault(key, field) == field, "Incompatible external field"
                    )
            seen.add(name)
        self.inputs = frozenset(external)

    def decide(self, facts):  # type: (Mapping[str,object]) -> Trace
        require(set(facts) == self.inputs, "Unexpected pipeline inputs")
        data = dict(facts)
        trace = {}
        for name, table in self.steps.items():
            trace[name] = table.decide({key: data[key] for key in table._fields})
            data[name] = trace[name].value
        return frozen(trace)

    def diagram(self):  # type: () -> tuple[tuple[str,str],...]
        """Dependency edges suitable for local rendering."""
        return tuple(
            (source, target)
            for target, m in self.steps.items()
            for source in m._fields
            if source in self.steps
        )
