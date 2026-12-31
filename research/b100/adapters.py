"""Optional bindings only after local provenance and version checks."""

import json
from hashlib import sha256
from importlib import import_module
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from types import SimpleNamespace

from decisionroom import Matrix
from decisionroom.dmn import export_dmn
from decisionroom.matrix import Record
from research.policy.oracle import problems

from .cases import Row, Run, document, domains, keys, manual, normalize

native = ("python", "standard", "compiled")
optional = (
    "zen-engine",
    "rule-engine",
    "business-rules",
    "durable_rules",
    "SpiffWorkflow",
    "pyDMNrules",
)
pins = {
    k: v
    for line in Path("requirements-lab.txt").read_text().splitlines()
    for k, v in [line.split("==")]
    if k in optional
}


def provenance(name: str) -> dict[str, str]:
    pin = pins.get(name, "")
    lock = Path(__file__).with_name("zen-pin.json")
    expected = ""
    if name == "zen-engine" and lock.is_file():
        data = json.loads(lock.read_text())
        if data.get("source") and data.get("distribution") == name:
            pin = data["version"]
            expected = data["record_sha256"]
    result = {"name": name, "pin": pin, "status": "blocked"}
    try:
        d = distribution(name)
    except PackageNotFoundError:
        return result | {"reason": "missing distribution"}
    digest = sha256((d.read_text("RECORD") or "").encode()).hexdigest()
    result.update(
        version=d.version,
        license=d.metadata.get("License-Expression") or d.metadata.get("License", "unknown"),
        record=digest,
    )
    if name == "zen-engine" and (not d.read_text("RECORD") or expected != digest):
        return result | {"reason": "missing or mismatched reviewed RECORD"}
    if not pin or d.version != pin:
        return result | {"reason": "missing or mismatched reviewed pin"}
    return result | {"status": "unrun"}


def zen_graph(d: str) -> Record:
    doc = document(d)
    inputs = [{"id": k, "name": k, "field": k} for k in keys]
    rows = []
    for i, r in enumerate(doc["rules"]):
        cells = dict.fromkeys(keys, "")
        for k, op, v in r["when"]:
            cells[k] = str(v) if op == "==" else f"{op} {v}"
        rows.append({**cells, "_id": str(i), "route": json.dumps(r["then"])})
    table = {
        "hitPolicy": "first",
        "inputs": inputs,
        "outputs": [{"id": "route", "name": "route", "field": "route"}],
        "rules": rows,
    }
    return {
        "contentType": "application/vnd.gorules.decision",
        "nodes": [
            {
                "id": i,
                "name": i,
                "type": kind,
                "position": {"x": j * 300, "y": 0},
                "content": table if i == "table" else {},
            }
            for j, (i, kind) in enumerate(
                (("start", "inputNode"), ("table", "decisionTableNode"), ("end", "outputNode"))
            )
        ],
        "edges": [
            {"id": a + b, "sourceId": a, "targetId": b, "type": "edge"}
            for a, b in (("start", "table"), ("table", "end"))
        ],
    }


def adapter(name: str, d: str) -> Run:
    doc = document(d)
    if name == "python":
        return manual(d)
    if name == "standard":
        return Matrix(doc).evaluate
    if name == "compiled":
        return Matrix(doc).compiled().evaluate
    if name not in optional:
        raise ValueError(name)
    info = provenance(name)
    if info["status"] == "blocked":
        raise ModuleNotFoundError(str(info))
    if name == "zen-engine":
        decision = (
            import_module("zen").ZenEngine().create_decision(json.dumps(zen_graph(d)).encode())
        )
        return lambda x: decision.evaluate(x)["result"]["route"]
    buy = domains.index(d)
    limit = 200000 if buy else 75000
    a, b, c = ("director", "finance", "manager") if buy else ("safety", "quality", "manager")
    if name == "rule-engine":
        expr = import_module("rule_engine").Rule(
            f'(flagged == 1 or (kind == 0 and quantity {"<" if buy else ">="} 2)) ? "{a}" : ((cents >= {limit} or days < 0) ? "{b}" : "{c}")'
        )
        return lambda x: expr.evaluate(x)
    if name == "business-rules":
        run_all = import_module("business_rules.engine").run_all
        numeric = import_module("business_rules.variables").numeric_rule_variable

        def variable(k: str) -> object:
            def read(self: SimpleNamespace) -> object:
                return self.row[k]

            return numeric(read)

        variables = type("Variables", (), {k: variable(k) for k in keys})()

        class Action:
            result = c

            def choose(self, label: str) -> None:
                self.result = label

        action = Action()
        ops = {"==": "equal_to", ">=": "greater_than_or_equal_to", "<": "less_than"}
        rules = [
            {
                "conditions": {
                    "all": [
                        {"name": k, "operator": ops[op], "value": v} for k, op, v in r["when"]
                    ]
                },
                "actions": [{"name": "choose", "params": {"label": r["then"]}}],
            }
            for r in doc["rules"][:-1]
        ]

        def business(x: Row) -> str:
            variables.row = x
            action.result = c
            run_all(rules, variables, action, stop_on_first_trigger=True)
            return action.result

        return business
    if name == "durable_rules":
        lang = import_module("durable.lang")
        m = lang.m
        with lang.ruleset(d):
            risk = m.quantity < 2 if buy else m.quantity >= 2
            safe = m.quantity >= 2 if buy else m.quantity < 2
            other = (m.flagged == 0) & ((m.kind != 0) | safe)

            def set_label(label: str) -> object:
                def assign(ctx: SimpleNamespace) -> None:
                    ctx.s.route = label

                return assign

            lang.when_all((m.flagged == 1) | ((m.kind == 0) & risk))(set_label(a))
            lang.when_all(other & ((m.cents >= limit) | (m.days < 0)))(set_label(b))
            lang.when_all(other & (m.cents < limit) & (m.days >= 0))(set_label(c))
        return lambda x: lang.post(d, x.copy())["route"]
    text = export_dmn(Matrix(doc))
    if name == "pyDMNrules":
        engine = import_module(name).DMN()
        if engine.useXML(text):
            raise ValueError("DMN import")

        def decide(x: Row) -> object:
            status, result = engine.decide(x.copy())
            if status:
                raise ValueError(str(status))
            return result["Result"]["route"]

        return decide
    parser = import_module("SpiffWorkflow.dmn.parser.DMNParser").DMNParser(
        None,
        import_module("lxml.etree").fromstring(text.encode()),
        {"dmn": "https://www.omg.org/spec/DMN/20191111/MODEL/"},
    )
    parser.parse()
    spiff = import_module("SpiffWorkflow.dmn.engine.DMNEngine").DMNEngine(
        parser.decision.decisionTables[0]
    )
    task = SimpleNamespace(
        workflow=SimpleNamespace(
            script_engine=import_module(
                "SpiffWorkflow.bpmn.script_engine.python_engine"
            ).PythonScriptEngine()
        )
    )

    def choose(x: Row) -> object:
        task.data = x.copy()
        return spiff.result(task)["route"]

    return choose


def parity(run: Run, d: str) -> list[Row]:
    p = problems[domains.index(d)]
    batch = []
    for f in p.points():
        x = normalize(d, f)
        expected = p.answer(f)
        got = run(x.copy())
        if type(got) is not type(expected) or got != expected:
            raise AssertionError((x, got, expected))
        batch.append(x)
    return batch
