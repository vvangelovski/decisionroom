from unittest import TestCase

from decisionroom import Matrix
from decisionroom.dmn import compatibility, export_dmn, load_dmn
from decisionroom.examples import example
from decisionroom.matrix import Record
from research.policy.oracle import problems

from .adapters import adapter, native, optional, parity, provenance, zen_graph
from .cases import document, normalize, scale_check, scenarios


class Contract(TestCase):
    def test_mapping(self) -> None:
        for p in problems[:2]:
            d = p.name
            rows = zen_graph(d)["nodes"][1]["content"]["rules"]
            self.assertEqual(len(rows), 5)
            self.assertEqual(rows[1]["quantity"], "< 2" if d == "procurement" else ">= 2")
            self.assertEqual(rows[-1]["route"], '"manager"')
            with self.assertRaises(ValueError):
                normalize(d, {})
            with self.assertRaises(ValueError):
                normalize(d, {**p.points()[0], p.lock: 1})
            with self.assertRaises(AssertionError):
                parity(lambda x: "manager", d)
            for engine in native:
                batch = parity(adapter(engine, d), d)
                self.assertEqual(len({tuple(x.values()) for x in batch}), 32)
            m = Matrix(document(d))
            tie = normalize(
                d, {**p.points()[0], p.lock: True, p.directional: p.axes[p.directional][0]}
            )
            receipt = m.decide(tie).evidence
            self.assertEqual(receipt["selected"], ["Immediate review"])
            self.assertIn("Overdue", receipt["matches"])
            self.assertEqual(receipt["matches"][-1], "Standard")

    def test_optional(self) -> None:
        for name in optional:
            if provenance(name)["status"] == "blocked":
                with self.assertRaises(ModuleNotFoundError):
                    adapter(name, "maintenance")

    def test_scale(self) -> None:
        for name in native:
            self.assertEqual(scale_check(10, False, name, True), [0, 9])
            self.assertEqual(scale_check(10, True, name, True), [0, 0])
        self.assertEqual(scale_check(10, False, "standard"), [0, 9, None])
        with self.assertRaises(NotImplementedError):
            scale_check(10, False, "compiled")
        with self.assertRaises(NotImplementedError):
            scale_check(10000, False, "standard")

    def test_scenarios(self) -> None:
        self.assertEqual(len(scenarios()["impact"]), 3)

    def test_xml(self) -> None:
        for p in problems[:2]:
            doc = example(p.name)
            m = Matrix(doc)
            xml = export_dmn(m)
            restored = load_dmn(xml, fields=doc["fields"], domain=p.name, version=3)
            for f in p.points():
                self.assertEqual(restored.evaluate(f), p.answer(f))
            issue = compatibility(
                xml.replace('hitPolicy="FIRST"', 'hitPolicy="PRIORITY"'),
                fields=doc["fields"],
                domain=p.name,
                version=3,
            )
            self.assertFalse(issue["supported"])
            self.assertTrue(issue["issues"])
        for mode in ("unique", "collect", "sum"):
            spec: Record = {
                "domain": "bands",
                "version": 1,
                "fields": {"x": {"type": "integer", "min": 0, "max": 3}},
                "mode": mode,
                "rules": [
                    {"name": "mid", "when": [["x", ">=", 1], ["x", "<=", 2]], "then": 2},
                    {"name": "low", "when": [["x", "<", 1]], "then": 1},
                    {"name": "high", "when": [["x", ">", 2]], "then": 3},
                ],
            }
            if mode != "unique":
                spec["rules"].append({"name": "extra", "when": [], "then": 4})
            xml = export_dmn(Matrix(spec), extended=True)
            other = load_dmn(
                xml, fields=spec["fields"], domain="bands", version=1, extended=True
            )
            for i, v in enumerate((1, 2, 2, 3)):
                self.assertEqual(
                    other.evaluate({"x": i}),
                    v if mode == "unique" else (v, 4) if mode == "collect" else v + 4,
                )

    def test_graph_cells(self) -> None:
        from .cases import Row, keys

        for p in problems[:2]:
            graph = zen_graph(p.name)
            content = graph["nodes"][1]["content"]
            self.assertEqual(content["hitPolicy"], "first")

            def decode(x: Row, table: Record = content) -> object:
                import json

                def accepts(k: str, cell: str) -> bool:
                    if not cell:
                        return True
                    if cell.startswith("< "):
                        return x[k] < int(cell[2:])
                    if cell.startswith(">= "):
                        return x[k] >= int(cell[3:])
                    return x[k] == int(cell)

                for r in table["rules"]:
                    if all(accepts(k, r[k]) for k in keys):
                        return json.loads(r["route"])
                raise AssertionError("gap")

            parity(decode, p.name)
            content["rules"].reverse()
            with self.assertRaises(AssertionError):
                parity(decode, p.name)
