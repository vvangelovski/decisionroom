"""One literal FIRST or UNIQUE table in DMN 1.3 with an explicit bounded schema."""

import json
import re
import typing
from collections.abc import Mapping
from decimal import Decimal
from xml.etree import ElementTree as ET

from .compose import Pipeline
from .matrix import Field, Matrix, require

type Fields = Mapping[str, Mapping[str, object]]


class Schema(typing.TypedDict):
    fields: Fields
    domain: str
    version: int


type Steps = Mapping[str, Schema]
type Decisions = dict[str, Matrix]
type Linked = Pipeline


def _child(node: ET.Element, tag: str) -> ET.Element:
    child = node.find(tag)
    if child is None:
        raise ValueError("Missing " + tag)
    return child


NS = "https://www.omg.org/spec/DMN/20191111/MODEL/"
TYPES = {
    "integer": "number",
    "decimal": "number",
    "boolean": "boolean",
    "date": "date",
    "category": "string",
}


def literal(value: object, kind: str) -> str:
    if kind == "date":
        if not isinstance(value, str):
            raise ValueError("Expected date literal")
        return 'date("' + value + '")'
    if kind == "decimal":
        if not isinstance(value, (Decimal, int, str)):
            raise ValueError("Expected decimal literal")
        return format(Decimal(value), "f")
    return json.dumps(value, ensure_ascii=False)


def export_dmn(table, *, extended=False):  # type: (Matrix,bool) -> str
    doc = table.publish().document
    require(extended or doc["mode"] in ("first", "unique"), "Only FIRST and UNIQUE")
    kinds = {type(r["then"]) for r in doc["rules"]}
    require(len(kinds) == 1, "Mixed result types")
    require("route" not in doc["fields"], "Reserved output name route")
    root = ET.Element(
        "definitions", xmlns=NS, id="policy", name="Policy", namespace="urn:decisionroom"
    )
    dec = ET.SubElement(root, "decision", id="dec", name="RouteDecision")
    grid = ET.SubElement(dec, "decisionTable", id="table1", hitPolicy=doc["mode"].upper())
    if doc["mode"] == "collect":
        grid.set("hitPolicy", "RULE ORDER")
    if doc["mode"] in ("count", "sum", "min", "max"):
        grid.set("hitPolicy", "COLLECT")
        grid.set("aggregation", doc["mode"].upper())
    for i, (k, s) in enumerate(doc["fields"].items()):
        item = ET.SubElement(grid, "input", id=f"col{i}", label=k)
        ET.SubElement(
            ET.SubElement(item, "inputExpression", typeRef=TYPES[s["type"]]), "text"
        ).text = k
    ET.SubElement(
        grid,
        "output",
        id="out",
        name="route",
        label="route",
        typeRef="string" if str in kinds else "number",
    )
    for i, r in enumerate(doc["rules"]):
        row = ET.SubElement(grid, "rule", id=f"r{i}")
        tests: dict[str, str] = {}
        groups: dict[str, list[tuple[str, object]]] = {}
        for k, op, v in r["when"]:
            if extended:
                groups.setdefault(k, []).append((op, v))
                continue
            require(k not in tests and op not in ("!=", "in"), "Unsupported unary test")
            tests[k] = ("" if op == "==" else op + " ") + literal(v, doc["fields"][k]["type"])
        if extended:
            tests = {k: unary(ts, doc["fields"][k]["type"]) for k, ts in groups.items()}
        for j, key in enumerate(doc["fields"]):
            ET.SubElement(
                ET.SubElement(row, "inputEntry", id=f"in{i}_{j}"), "text"
            ).text = tests.get(key, "-")
        ET.SubElement(ET.SubElement(row, "outputEntry", id=f"o{i}"), "text").text = literal(
            r["then"], "result"
        )
    return ET.tostring(root, encoding="unicode")


def parse_value(token: str, kind: str) -> object:
    if kind == "date":
        require(re.fullmatch(r'date\("\d{4}-\d\d-\d\d"\)', token), "Expected date literal")
        return token[6:-2]
    if kind == "decimal":
        require(re.fullmatch(r"-?\d+(?:\.\d+)?", token), "Expected fixed decimal")
        return token
    value = json.loads(token)
    require(
        type(value) is {"integer": int, "category": str, "boolean": bool}[kind], "Wrong literal"
    )
    return value


def load_dmn(text, *, fields, domain, version, extended=False):  # type: (str, Fields,str,int,bool) -> Matrix
    require(
        type(text) is str and len(text) <= 262144 and "<!" not in text,
        "Use plain XML under 256 KiB",
    )
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ValueError("Malformed XML") from e
    tags = {
        "definitions": {"decision"},
        "decision": {"decisionTable"},
        "decisionTable": {"input", "output", "rule"},
        "input": {"inputExpression"},
        "inputExpression": {"text"},
        "output": set(),
        "rule": {"inputEntry", "outputEntry"},
        "inputEntry": {"text"},
        "outputEntry": {"text"},
        "text": set(),
    }
    for node in root.iter():
        require(node.tag.startswith("{" + NS + "}"), "Expected DMN 1.3")
        node.tag = node.tag.split("}", 1)[1]
        require(
            set(node.attrib)
            <= {"id", "name", "namespace", "label", "typeRef", "hitPolicy", "aggregation"},
            "Unsupported attributes",
        )
    for node in root.iter():
        require(
            node.tag in tags and all(c.tag in tags[node.tag] for c in node),
            "Unsupported element",
        )
    require(
        root.tag == "definitions" and len(root) == 1 and len(root[0]) == 1,
        "Expected one decision table",
    )
    grid = root[0][0]
    mode = grid.get("hitPolicy", "UNIQUE")
    agg = grid.get("aggregation")
    if agg:
        require(
            extended and mode == "COLLECT" and agg in ("SUM", "COUNT", "MIN", "MAX"),
            "Unsupported aggregation",
        )
        mode = agg
    elif extended and mode == "RULE ORDER":
        mode = "COLLECT"
    else:
        require(mode in ("FIRST", "UNIQUE"), "Unsupported hit policy")

    def token(element: ET.Element) -> str:
        require(len(element) == 1 and element[0].tag == "text", "Expected a single literal")
        return (element[0].text or "").strip()

    names: dict[str, str] = {}
    for col in grid.findall("input"):
        require(len(col) == 1, "Expected input expression")
        key = token(col[0])
        require(key in fields and key not in names, "Schema mismatch")
        kind = Field.build(fields[key]).kind
        require(col[0].get("typeRef") == TYPES[kind], "Schema mismatch")
        names[key] = kind
    outputs = grid.findall("output")
    require(
        set(names) == set(fields)
        and len(outputs) == 1
        and outputs[0].get("typeRef") in ("string", "number"),
        "Expected one typed output",
    )
    rows = []
    for i, r in enumerate(grid.findall("rule")):
        tests = []
        entries = r.findall("inputEntry")
        require(
            len(entries) == len(names) and len(r.findall("outputEntry")) == 1, "Wrong row width"
        )
        for key, cell in zip(names, entries, strict=True):
            t = token(cell)
            if t == "-":
                continue
            if extended:
                tests.extend(parse_unary(key, t, names[key]))
                continue
            match = re.fullmatch(r"(>=|<=|>|<)?\s*(.+)", t)
            if match is None:
                raise ValueError("Bad unary test")
            tests.append([key, match[1] or "==", parse_value(match[2], names[key])])
        output = parse_value(
            token(_child(r, "outputEntry")),
            "category" if outputs[0].get("typeRef") == "string" else "integer",
        )
        rows.append({"name": r.get("id", f"row{i}"), "when": tests, "then": output})
    return Matrix(
        {
            "fields": fields,
            "domain": domain,
            "version": version,
            "mode": mode.lower(),
            "rules": rows,
        }
    ).publish()


def unary(tests: list[tuple[str, object]], kind: str) -> str:
    if len(tests) == 1:
        op, v = tests[0]
        if op == "in":
            if not isinstance(v, list):
                raise ValueError("Expected list")
            return ", ".join(literal(x, kind) for x in v)
        if op == "!=":
            return f"not({literal(v, kind)})"
        return ("" if op == "==" else op + " ") + literal(v, kind)
    lower = [t for t in tests if t[0] in (">", ">=")]
    upper = [t for t in tests if t[0] in ("<", "<=")]
    require(
        len(tests) == 2 and len(lower) == len(upper) == 1, "Expected two interval endpoints"
    )
    return (
        ("[" if lower[0][0] == ">=" else "(")
        + literal(lower[0][1], kind)
        + ".."
        + literal(upper[0][1], kind)
        + ("]" if upper[0][0] == "<=" else ")")
    )


def parse_unary(key: str, t: str, kind: str) -> list[list[object]]:
    if t.startswith("not(") and t.endswith(")"):
        return [[key, "!=", parse_value(t[4:-1], kind)]]
    if t[0:1] in ("(", "[") and t[-1:] in (")", "]") and ".." in t:
        left, right = t[1:-1].split("..", 1)
        return [
            [key, ">=" if t[0] == "[" else ">", parse_value(left.strip(), kind)],
            [key, "<=" if t[-1] == "]" else "<", parse_value(right.strip(), kind)],
        ]
    parts = re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', t)
    if len(parts) > 1:
        return [[key, "in", [parse_value(v.strip(), kind) for v in parts]]]
    match = re.fullmatch(r"(>=|<=|>|<)?\s*(.+)", t)
    if match is None:
        raise ValueError("Bad test")
    return [[key, match[1] or "==", parse_value(match[2], kind)]]


def compatibility(text, **schema):  # type: (str, **typing.Unpack[Schema]) -> dict[str,object]
    try:
        policy = load_dmn(text, extended=True, **schema)
        return {
            "supported": True,
            "mode": policy.document["mode"],
            "issues": [],
            "differences": ["Rule IDs replace row names", "Caller supplies input bounds"],
        }
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        return {"supported": False, "issues": [str(exc)], "differences": []}


def export_context(**outputs):  # type: (**Matrix) -> str
    """Combine identical condition grids into one multi-output decision."""
    require(outputs and all(k.isidentifier() for k in outputs), "Name each output")
    root = None
    template = None
    for name, m in outputs.items():
        doc = m.document
        sig = (doc["mode"], doc["fields"], [r["when"] for r in doc["rules"]])
        require(
            doc["mode"] in ("first", "unique") and (template is None or template == sig),
            "Context grids must agree",
        )
        template = sig
        item = ET.fromstring(export_dmn(m, extended=True))
        grid = item[0][0]
        node = _child(grid, "{*}output")
        node.set("name", name)
        node.set("label", name)
        node.set("id", "output_" + name)
        for j, r in enumerate(grid.findall("{*}rule")):
            _child(r, "{*}outputEntry").set("id", f"cell{j}_{name}")
        if root is None:
            root = item
        else:
            base = root[0][0]
            base.insert(len(base) - len(base.findall("{*}rule")), node)
            for a, b in zip(base.findall("{*}rule"), grid.findall("{*}rule"), strict=True):
                a.append(_child(b, "{*}outputEntry"))
    if root is None:
        raise ValueError("Name each output")
    return ET.tostring(root, encoding="unicode")


def load_context(text, **schema):  # type: (str, **typing.Unpack[Schema]) -> Decisions
    require(type(text) is str and len(text) <= 262144 and "<!" not in text, "Invalid context")
    from copy import deepcopy

    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("Malformed XML") from exc
    require(len(root) == 1 and len(root[0]) == 1, "One context table required")
    result: Decisions = {}
    outputs = root[0][0].findall("{*}output")
    require(0 < len(outputs) <= 32, "Expected 1–32 outputs")
    for i, node in enumerate(outputs):
        name = node.get("name", "")
        require(name.isidentifier() and name not in result, "Name each output once")
        copy = deepcopy(root)
        grid = copy[0][0]
        require(
            grid.get("hitPolicy", "UNIQUE") in ("FIRST", "UNIQUE"), "Wrong context strategy"
        )
        for j, other in enumerate(grid.findall("{*}output")):
            if i != j:
                grid.remove(other)
        for row in grid.findall("{*}rule"):
            entries = row.findall("{*}outputEntry")
            require(len(entries) == len(outputs), "Wrong output width")
            for j, entry in enumerate(entries):
                if i != j:
                    row.remove(entry)
        result[name] = load_dmn(ET.tostring(copy, encoding="unicode"), extended=True, **schema)
    return result


def export_pipeline(pipeline):  # type: (Linked) -> str
    """Linked decision tables in dependency order, using local references."""
    root = ET.Element(
        f"{{{NS}}}definitions", id="model", name="Model", namespace="urn:decisionroom"
    )
    refs: dict[str, str] = {}
    for i, (name, m) in enumerate(pipeline.steps.items()):
        require(name.isidentifier(), "Use identifier step names")
        dec = ET.fromstring(export_dmn(m, extended=True))[0]
        for node in dec.iter():
            if "id" in node.attrib:
                node.set("id", f"s{i}_" + node.attrib["id"])
        dec.set("name", name)
        for source, target in pipeline.diagram():
            if target == name:
                req = ET.Element(f"{{{NS}}}informationRequirement")
                ET.SubElement(req, f"{{{NS}}}requiredDecision", href="#" + refs[source])
                dec.insert(len(dec) - 1, req)
        refs[name] = dec.attrib["id"]
        root.append(dec)
    return ET.tostring(root, encoding="unicode")


def load_pipeline(text, schemas):
    # type: (str,Steps) -> Linked
    require(type(text) is str and len(text) <= 262144 and "<!" not in text, "Invalid model")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("Malformed XML") from exc
    ns = "{" + NS + "}"
    require(root.tag == ns + "definitions" and 1 <= len(root) <= 32, "Expected 1–32 decisions")
    refs: dict[str, str] = {}
    steps: Decisions = {}
    links: set[tuple[str, str]] = set()
    for dec in root:
        key = dec.get("name", "")
        uid = dec.get("id", "")
        require(
            dec.tag == ns + "decision"
            and uid
            and ("#" + uid) not in refs
            and key.isidentifier()
            and key in schemas
            and key not in steps,
            "Invalid decision",
        )
        require(len(dec) > 0 and dec[-1].tag == ns + "decisionTable", "Expected table")
        for req in list(dec)[:-1]:
            require(
                req.tag == ns + "informationRequirement"
                and len(req) == 1
                and req[0].tag == ns + "requiredDecision"
                and not len(req[0]),
                "Expected local dependency",
            )
            src = refs.get(req[0].get("href", ""))
            if not src or (src, key) in links:
                raise ValueError("Unknown or duplicate dependency")
            links.add((src, key))
            dec.remove(req)
        model = ET.Element(root.tag, root.attrib)
        model.append(dec)
        steps[key] = load_dmn(
            ET.tostring(model, encoding="unicode"), extended=True, **schemas[key]
        )
        refs["#" + uid] = key
    result = Pipeline(**steps)
    require(
        set(steps) == schemas.keys() and set(result.diagram()) == links,
        "Dependency or schema mismatch",
    )
    return result
