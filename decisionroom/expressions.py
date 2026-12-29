"""Trusted expression trees. No string evaluation or implicit Python calls."""

from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass
from decimal import FloatOperation, Inexact, localcontext
from operator import add, contains, eq, ge, gt, le, lt, mul, ne, sub, truediv

from .compat import frozen
from .matrix import require

OPS = {
    "+": add,
    "-": sub,
    "*": mul,
    "/": truediv,
    "<": lt,
    "<=": le,
    ">": gt,
    ">=": ge,
    "==": eq,
    "!=": ne,
    "contains": contains,
}


def read(obj, name):
    if isinstance(obj, Mapping):
        return obj[name]
    if is_dataclass(obj) and name in {f.name for f in fields(obj)}:
        return getattr(obj, name)
    raise ValueError(f"Missing field {name}")


@dataclass(frozen=True, eq=False)
class Expr:
    op: str
    args: tuple

    def __bool__(self):
        raise TypeError("Pass separate conditions")

    def __add__(self, x):
        return Expr("+", (self, x))

    def __sub__(self, x):
        return Expr("-", (self, x))

    def __mul__(self, x):
        return Expr("*", (self, x))

    def __truediv__(self, x):
        return Expr("/", (self, x))

    def __gt__(self, x):
        return Expr(">", (self, x))

    def __lt__(self, x):
        return Expr("<", (self, x))

    def __ge__(self, x):
        return Expr(">=", (self, x))

    def __le__(self, x):
        return Expr("<=", (self, x))

    def is_(self, x):
        return Expr("==", (self, x))

    def is_not(self, x):
        return Expr("!=", (self, x))

    def contains(self, x):
        return Expr("contains", (self, x))

    def coalesce(self, x):
        return Expr("coalesce", (self, x))


def ref(path):
    require(
        all(k.isidentifier() and not k.startswith("_") for k in path.split(".")), "Invalid path"
    )
    return Expr("field", (path,))


def call(name, *args):
    return Expr("call", (name, *args))


@dataclass(frozen=True)
class Result:
    rule: str
    value: object
    derived: Mapping


class Expressions:
    capabilities = frozenset({"evaluate", "trace"})

    def __init__(self, *, functions=None, derived=None):
        self.functions = frozen(functions or {})
        self.derived = frozen(derived or {})
        self.rows = []

    def when(self, name, *conditions, then):
        require(all(isinstance(c, Expr) for c in conditions), "Conditions require expressions")
        require(name and all(row[0] != name for row in self.rows), "Duplicate or empty name")
        self.rows.append((name, conditions, then))
        return self

    def decide(self, facts):
        derived = {}
        memo = {}

        def run(e):
            if type(e) is float:
                raise TypeError("Use Decimal")
            if not isinstance(e, Expr):
                return e
            if id(e) in memo:
                return memo[id(e)]
            op, args = e.op, e.args
            if op == "field":
                head, *tail = args[0].split(".")
                if head in self.derived:
                    require(head in derived, "Forward reference or derived cycle")
                    value = derived[head]
                else:
                    value = read(facts, head)
                for k in tail:
                    value = read(value, k)
            elif op == "call":
                require(args[0] in self.functions, "Unregistered function")
                value = self.functions[args[0]](*(run(v) for v in args[1:]))
            elif op == "coalesce":
                value = run(args[0])
                if value is None:
                    value = run(args[1])
            else:
                a, b = map(run, args)
                if op == "/" and type(a) is int and type(b) is int:
                    from decimal import Decimal

                    a = Decimal(a)
                value = OPS[op](a, b)
            if type(value) is float:
                raise TypeError("Use Decimal")
            memo[id(e)] = value
            return value

        with localcontext() as ctx:
            ctx.prec = 60
            ctx.traps[Inexact] = ctx.traps[FloatOperation] = True
            for k, v in self.derived.items():
                derived[k] = run(v)
            for name, conditions, then in self.rows:
                for c in conditions:
                    verdict = run(c)
                    require(type(verdict) is bool, "Expected Boolean condition")
                    if not verdict:
                        break
                else:
                    return Result(name, run(then), frozen(derived))
        raise ValueError("No match")

    def evaluate(self, facts):
        return self.decide(facts).value
