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


class InvalidInputs(TestCase):
    def test_malformed_expressions(self):
        from decisionroom.expressions import Expr

        for expr, message in (
            (Expr("field", (1,)), "Expected path"),
            (Expr("call", (False,)), "Expected function name"),
            (ref("name"), "Missing field"),
        ):
            with self.subTest(expr=expr), self.assertRaisesRegex(ValueError, message):
                Expressions().when("read", then=expr).evaluate(object())
        policy = Expressions().when("read", then=ref("value").coalesce(42))
        self.assertEqual(policy.evaluate({"value": 0}), 0)
        self.assertEqual(policy.evaluate({"value": None}), 42)

    def test_dmn_literals(self):
        from decisionroom.dmn import literal, parse_unary, unary

        with self.assertRaisesRegex(ValueError, "date literal"):
            literal(20250101, "date")
        with self.assertRaisesRegex(ValueError, "decimal literal"):
            literal(1.1, "decimal")
        with self.assertRaisesRegex(ValueError, "Expected list"):
            unary([("in", "12")], "integer")
        with self.assertRaisesRegex(ValueError, "Bad test"):
            parse_unary("x", "", "integer")

    def test_invalid_field_values(self):
        from decisionroom.matrix import Field

        with self.assertRaisesRegex(ValueError, "Expected date"):
            Field("date").number(20250101)
        with self.assertRaisesRegex(ValueError, "Unknown field type"):
            Field("unsupported").number(1)

    def test_module_entrypoint(self):
        import json
        import runpy
        from contextlib import redirect_stdout
        from io import StringIO

        stream = StringIO()
        with (
            patch.object(sys, "argv", ["decisionroom", "init", "maintenance"]),
            redirect_stdout(stream),
            self.assertRaises(SystemExit) as exit_status,
        ):
            runpy.run_module("decisionroom", run_name="__main__")
        self.assertEqual(exit_status.exception.code, 0)
        self.assertTrue(json.loads(stream.getvalue())["rules"])

    def test_studio_collect_target(self):
        from decisionroom.studio import simulate

        draft = sample().document
        draft["mode"] = "collect"
        result = simulate({"draft": draft, "facts": {"x": 0}, "target": [7, 0]})
        self.assertEqual(result["receipt"]["value"], [0])
        self.assertEqual(result["nearest"]["facts"], {"x": 1})
        self.assertEqual(result["nearest"]["receipt"]["value"], [7, 0])
        self.assertNotIn("changes", result)

    def test_invalid_policy_file(self):
        import json
        from contextlib import redirect_stderr
        from io import StringIO
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from decisionroom.cli import main

        errors = StringIO()
        with TemporaryDirectory() as folder, redirect_stderr(errors):
            path = Path(folder) / "invalid.json"
            path.write_text("[]", encoding="utf-8")
            self.assertEqual(main(["check", str(path)]), 2)
        self.assertEqual(json.loads(errors.getvalue())["error"], "Expected JSON object")
