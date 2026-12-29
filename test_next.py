import builtins
import itertools
import pickle
import random
import unittest
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from types import MappingProxyType
from typing import Annotated, Literal

from decisionroom import MISSING, Matrix, Pipeline
from decisionroom.compat import frozen
from decisionroom.dmn import export_dmn, load_dmn
from decisionroom.dsl import Bounds, Rules, boolean, category, infer, integer
from decisionroom.examples import cases, example


class Supplier(StrEnum):
    LOCAL = "local"
    NEW = "new"


@dataclass(frozen=True)
class Order:
    amount: Annotated[Decimal, Bounds(Decimal("0"), Decimal("1000"))]
    supplier: Supplier
    kind: Literal["goods", "service"]
    due: date
    high: bool
    bids: int


def small(a=2, b=2):
    x = integer("x", 0, 4)
    y = integer("y", 0, 4)
    return (
        Rules("small", 1, x, y)
        .when("x", x >= a, then="A")
        .when("y", y >= b, then="B")
        .when("default", then="C")
        .build()
    )


class Contracts(unittest.TestCase):
    def test_runtime(self):
        self.assertIs(pickle.loads(pickle.dumps(MISSING)), MISSING)
        data = frozen({"x": 1, "y": 2})
        self.assertEqual(small().evaluate(data), "B")
        with self.assertRaises(TypeError):
            data["x"] = 3
        if hasattr(builtins, "sentinel"):
            self.assertIsInstance(MISSING, builtins.sentinel)
            self.assertIsInstance(data, builtins.frozendict)
        else:
            self.assertIsInstance(data, MappingProxyType)

    def test_dataclasses(self):
        c = infer(Order)
        m = (
            Rules.for_model(Order)
            .when(
                "fast", c["amount"] < Decimal("100"), c["supplier"].is_(Supplier.LOCAL), then=1
            )
            .when("slow", then=0)
            .build()
        )
        o = Order(Decimal("2"), Supplier.LOCAL, "goods", date.today(), False, 3)
        self.assertEqual(m.evaluate(o), 1)
        self.assertEqual(m.compiled().evaluate(o), 1)
        with self.assertRaises(TypeError):
            infer(str)

        @dataclass
        class Bad:
            raw: str

        with self.assertRaises(TypeError):
            infer(Bad)

        @dataclass
        class BadBound:
            n: Annotated[int, Bounds(0, "wrong")]

        with self.assertRaises(TypeError):
            infer(BadBound)

    def test_pipelines(self):
        flag = boolean("high")
        lib = Rules("lib", 1, flag).when("high", flag.is_(True), then="review")
        first = (
            Rules("case", 1, flag)
            .include(lib, prefix="common.")
            .when("default", then="clear")
            .build()
        )
        c = category("risk", "review", "clear")
        next_step = (
            Rules("route", 1, c)
            .when("review", c.is_("review"), then="manager")
            .when("clear", then="buyer")
            .build()
        )
        pipe = Pipeline(risk=first, route=next_step)
        self.assertEqual(pipe.decide({"high": True})["route"].value, "manager")
        with self.assertRaises(ValueError):
            pipe.decide({"high": False, "risk": "clear"})
        with self.assertRaises(ValueError):
            Pipeline(route=next_step, risk=first)
        with self.assertRaises(ValueError):
            Rules("bad", 1).include(lib)
        with self.assertRaises(ValueError):
            lib.include(lib)
        with self.assertRaises(ValueError):
            Pipeline()

    def test_partial(self):
        m = small()
        self.assertEqual(m.partial({"x": 4}).value, "A")
        self.assertIsNone(m.partial({"x": 4}).next_question)
        result = m.partial({"y": MISSING, "x": 0})
        self.assertEqual(result.required_facts, ("y",))
        self.assertIs(result.value, MISSING)
        self.assertEqual(result.next_question, "y")
        self.assertEqual(result.possible_outcomes, {"B", "C"})
        self.assertEqual(m.partial({}).required_facts, ("x", "y"))
        for bad in [{"x": None}, {"extra": 1}, {"x": 5}]:
            with self.assertRaises(ValueError):
                m.partial(bad)
        with self.assertRaises(ValueError):
            m.partial({}, limit=1)

    def test_diff(self):
        a = small()
        diff = a.diff(small(3))
        self.assertFalse(diff.equivalent)
        self.assertEqual((diff.changed, diff.total), (5, 25))
        for case in diff.counterexamples:
            self.assertNotEqual(a.evaluate(case), small(3).evaluate(case))
        doc = a.document
        doc["mode"] = "unique"
        self.assertTrue(a.diff(Matrix(doc)).new_conflicts)
        with self.assertRaises(ValueError):
            a.diff(a, limit=1)
        with self.assertRaises(ValueError):
            a.diff(Matrix(example("maintenance")))

    def test_exhaustive(self):
        rows = [{"x": x, "y": y} for x, y in itertools.product(range(5), repeat=2)]
        rng = random.Random(813)
        for _ in range(40):
            a, b = (
                small(rng.randrange(5), rng.randrange(5)),
                small(rng.randrange(5), rng.randrange(5)),
            )
            self.assertEqual(
                a.diff(b).changed, sum(a.evaluate(r) != b.evaluate(r) for r in rows)
            )
            base = rng.choice(rows)
            opts = {"x": base["x"]}
            self.assertEqual(
                a.partial(opts).possible_outcomes,
                {a.evaluate(r) for r in rows if r["x"] == base["x"]},
            )
            target = rng.choice(["A", "B", "C"])
            ranked = sorted(
                (
                    abs(r["x"] - base["x"]) * 2 + abs(r["y"] - base["y"]),
                    sum(r[k] != base[k] for k in r),
                    r["x"],
                    r["y"],
                )
                for r in rows
                if a.evaluate(r) == target and r["x"] <= base["x"]
            )
            out = a.alternatives(
                base, target, costs={"x": 2}, directions={"x": "decrease"}, count=5
            )
            self.assertEqual(
                ranked[:5],
                [(r["cost"], r["count"], r["facts"]["x"], r["facts"]["y"]) for r in out],
            )
            for r in out:
                self.assertEqual(a.replay(r["receipt"]).value, target)

    def test_constraints(self):
        a = small()
        row = {"x": 0, "y": 0}
        self.assertFalse(a.alternatives(row, "A", locked=["x"]))
        for bad in [
            {"count": 0},
            {"costs": {"x": -1}},
            {"directions": {"x": "left"}},
            {"locked": ["z"]},
            {"limit": 1},
        ]:
            with self.assertRaises(ValueError):
                a.alternatives(row, "A", **bad)

    def test_compiled(self):
        for d in ("maintenance", "procurement"):
            m = Matrix(example(d))
            plan = m.compiled()
            items = list(cases(d))
            values = list(m.batch(items))
            for backend in ["threads", "processes", "auto"]:
                self.assertEqual(
                    list(plan.batch(items, workers=2, chunk_size=31, backend=backend)), values
                )
            self.assertEqual(list(plan.batch(items)), values)
            with self.assertRaises(ValueError):
                list(plan.batch(items, workers=0))
            for bad in [
                {},
                dict.fromkeys(items[0], None),
                {**items[0], next(iter(items[0])): 1},
            ]:
                with self.assertRaises(ValueError):
                    plan.evaluate(bad)
            key = "amount" if d == "procurement" else "cost"
            for value in [Decimal("12.00"), "1.00", "0", "9.1", "002.04", "1E+4"]:
                row = items[0] | {key: value}
                self.assertEqual(plan.evaluate(row), m.evaluate(row))
            for value in ["-1", "NaN", "0.123", False, "100000000.00"]:
                with self.assertRaises(ValueError):
                    plan.evaluate(items[0] | {key: value})

    def test_mutants(self):
        for d in ("maintenance", "procurement"):
            suite = Matrix(example(d)).generate_tests()
            self.assertFalse(suite.coverage()["uncovered"])
            self.assertTrue(suite.mutations()["survived"])
            self.assertEqual(suite.strengthen().mutations()["score"], 1)
            compile(suite.export_pytest(), "test_generated.py", "exec")

    def test_dmn(self):
        for d in ("maintenance", "procurement"):
            m = Matrix(example(d))
            text = export_dmn(m)
            args = {"domain": d, "version": 1, "fields": m.document["fields"]}
            new = load_dmn(text, **args)
            self.assertTrue(m.diff(new).equivalent)
            for bad in [
                text.replace("FIRST", "ANY"),
                text.replace("decisionTable", "unknown"),
                text.replace("number", "string"),
                "<bad>",
                "<!DOCTYPE xml>",
                text.replace("inputEntry", "extensionElements"),
            ]:
                with self.assertRaises(ValueError):
                    load_dmn(bad, **args)
        with self.assertRaises(ValueError):
            export_dmn(Matrix(example("maintenance") | {"mode": "collect"}))
        doc = small().document
        doc["rules"][0]["when"][0] = ["x", "!=", 2]
        with self.assertRaises(ValueError):
            export_dmn(Matrix(doc))
