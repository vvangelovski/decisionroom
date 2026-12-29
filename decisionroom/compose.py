"""Ordered decisions with named, validated intermediate facts."""

from .compat import frozen
from .matrix import Matrix, require


class Pipeline:
    def __init__(self, **steps):
        require(bool(steps), "Empty pipeline")
        self.steps = frozen(
            {key: Matrix(table.document).publish() for key, table in steps.items()}
        )
        external = {}
        seen = set()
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

    def decide(self, facts):
        require(set(facts) == self.inputs, "Unexpected pipeline inputs")
        data = dict(facts)
        trace = {}
        for name, table in self.steps.items():
            trace[name] = table.decide({key: data[key] for key in table._fields})
            data[name] = trace[name].value
        return frozen(trace)

    def diagram(self):
        """Dependency edges suitable for local rendering."""
        return tuple(
            (source, target)
            for target, m in self.steps.items()
            for source in m._fields
            if source in self.steps
        )
