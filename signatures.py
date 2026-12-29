"""Regenerate the reference on the minimum supported CPython."""

import inspect
import sys
from importlib import import_module
from pathlib import Path

exports = {
    "": "Matrix Outcome DecisionTable rule otherwise Pipeline Policy Case Decision",
    "dsl": "Rules Bounds Column Ordered boolean integer money calendar category infer",
    "analysis": "Partial Difference",
    "reason": "Analysis Diagram Session minimum",
    "expressions": "Expressions Expr Result ref call",
    "registry": "Registry",
    "release": "BusinessCalendar Gate Release no_new_conflicts coverage_at_least mutation_score_at_least",
    "dmn": "export_dmn load_dmn compatibility export_context load_context export_pipeline load_pipeline",
    "batch": "Snapshot",
    "execution": "Compiled",
    "testing": "Suite",
    "examples": "example cases",
}
lines = [
    "# Signature index",
    "",
    "Generated from the Python 3.12 runtime with python -S signatures.py. Run with --check to detect drift. Factory results such as Outcome, Session and Compiled are shown for inspection. Create them through the documented methods. Private names and special operators are omitted. See API reference for input semantics and failure modes.",
    "",
]
for key, names in exports.items():
    module = import_module("decisionroom" + ("." + key if key else ""))
    lines.extend(["## " + module.__name__, ""])
    for name in names.split():
        obj = getattr(module, name)
        lines.extend(["### " + name, "", "```text", name + str(inspect.signature(obj))])
        if inspect.isclass(obj):
            for attr in sorted(dir(obj)):
                if attr.startswith("_"):
                    continue
                method = getattr(obj, attr)
                if isinstance(method, property):
                    lines.append(f"  .{attr} (property)")
                elif callable(method):
                    sig = inspect.signature(method)
                    args = list(sig.parameters.values())
                    if args and args[0].name == "self":
                        sig = sig.replace(parameters=args[1:])
                    lines.append(f"  .{attr}{sig}")
        lines.extend(["```", ""])
path = Path("docs/10-signatures.md")
text = "\n".join(lines)
if "--check" in sys.argv:
    if text != path.read_text():
        raise SystemExit("Reference drift")
else:
    path.write_text(text)
