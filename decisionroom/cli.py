"""Decisionroom CLI. JSON on stdout, structured diagnostics on stderr."""

import argparse
import json
import sys
from pathlib import Path
from time import perf_counter

from .examples import example
from .matrix import Matrix, require


def read(path: str | Path) -> object:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _document(data: object) -> dict[str, object]:
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object")
    return data


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="decisionroom")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("studio")
    scaffold = commands.add_parser("init")
    scaffold.add_argument("domain", choices=["maintenance", "procurement"])
    for name in [
        "check",
        "inspect",
        "explain",
        "diff",
        "test",
        "benchmark",
        "partial",
        "simplify",
        "export-tests",
    ]:
        p = commands.add_parser(name)
        p.add_argument("path")
        if name in ("explain", "diff", "benchmark", "partial"):
            p.add_argument("input")
    opts = parser.parse_args(args)
    action = opts.action
    result: dict[str, object]
    try:
        if action == "studio":
            from .studio import serve

            serve()
            return 0
        if action == "init":
            result = example(opts.domain)
        else:
            path = Path(opts.path)
            if action in ("check", "test"):
                files = sorted(path.glob("*.json")) if path.is_dir() else [path]
                require(files, "No JSON policies")
                result = {}
                for file in files:
                    m = Matrix(_document(read(file))).publish()
                    result[str(file)] = (
                        m.check()
                        if action == "check"
                        else m.generate_tests().strengthen().mutations()
                    )
            else:
                m = Matrix(_document(read(path)))
                if action == "inspect":
                    info = m.analyze()
                    result = {
                        "report": info.report,
                        "complexity": info.complexity,
                        "redundant": info.redundant_rules,
                        "subsumed": info.subsumed_rules,
                    }
                elif action == "simplify":
                    result = m.analyze().simplify().document
                elif action == "export-tests":
                    print(m.generate_tests().strengthen().export_pytest())
                    return 0
                else:
                    data = read(opts.input)
                    if action == "diff":
                        d = m.diff(Matrix(_document(data)))
                        result = {
                            "total": d.total,
                            "changed": d.changed,
                            "regions": d.regions,
                            "equivalent": d.equivalent,
                        }
                    elif action == "partial":
                        partial = m.partial(_document(data))
                        result = {
                            "outcomes": sorted(partial.possible_outcomes, key=repr),
                            "required": partial.required_facts,
                            "next": partial.next_question,
                        }
                    elif action == "explain":
                        out = m.decide(data)
                        result = {
                            "why": out.why(),
                            "evidence": out.evidence,
                            "sufficient": out.minimal_evidence,
                        }
                    else:
                        rows = data if isinstance(data, list) else [data]
                        plan = m.compiled()
                        start = perf_counter()
                        outputs = list(plan.batch(rows))
                        elapsed = perf_counter() - start
                        require(outputs == list(m.batch(rows)), "Output mismatch")
                        result = {"rows": len(rows), "seconds": elapsed}
        print(json.dumps(result, indent=2))
        return 0
    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        OSError,
        AttributeError,
        OverflowError,
    ) as exc:
        print(json.dumps({"action": action, "error": str(exc)}), file=sys.stderr)
        return 2
