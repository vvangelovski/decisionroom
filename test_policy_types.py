import sys
from decimal import Decimal
from importlib import import_module
from types import ModuleType
from unittest import TestCase
from unittest.mock import patch

from decisionroom import Matrix
from decisionroom.dmn import export_dmn, load_dmn
from decisionroom.expressions import Expressions, ref


def sample() -> Matrix:
    return Matrix(
        {
            "domain": "x",
            "mode": "first",
            "version": 1,
            "fields": {"x": {"type": "integer", "min": 0, "max": 2}},
            "rules": [
                {"name": "between", "when": [["x", ">", 0], ["x", "<", 2]], "then": 7},
                {"name": "other", "when": [], "then": 0},
            ],
        }
    )


class Contracts(TestCase):
    def test_interval(self) -> None:
        m = sample()
        xml = export_dmn(m, extended=True)
        other = load_dmn(xml, fields=m.document["fields"], domain="x", version=1, extended=True)
        self.assertEqual(list(other.batch([{"x": i} for i in range(3)])), [0, 7, 0])
        with self.assertRaises(ValueError):
            load_dmn(
                xml.replace("(0..2)", "?"),
                fields=m.document["fields"],
                domain="x",
                version=1,
                extended=True,
            )

    def test_expression(self) -> None:
        x = ref("sample.x")
        e = Expressions(derived={"half": x / 2}).when("ok", ref("half") > 0, then=ref("half"))
        self.assertEqual(e.evaluate({"sample": {"x": 1}}), Decimal("0.5"))
        with self.assertRaises(TypeError):
            e.evaluate({"sample": {"x": 1.0}})

    def test_serial(self) -> None:
        m = sample()
        points = [{"x": i} for i in range(3)]
        self.assertEqual(list(m.compiled().batch(points)), [0, 7, 0])
        self.assertEqual(m.prepare(points).index("x").preview(m)["changes"], [])

    def test_fixture_interface(self) -> None:
        # Capture registration only. No pytest installation is required.
        fake = ModuleType("pytest")
        fake.__dict__["fixture"] = lambda function: function
        with (
            patch.object(sys.modules["decisionroom"], "pytest_plugin", create=True),
            patch.dict(sys.modules, {"pytest": fake}),
        ):
            sys.modules.pop("decisionroom.pytest_plugin", None)
            plugin = import_module("decisionroom.pytest_plugin")
            build = plugin.checked_policy()
            self.assertEqual(build(sample().document).evaluate({"x": 1}), 7)
            with self.assertRaises(AssertionError):
                build(sample().document, [({"x": 1}, True)])
