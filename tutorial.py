"""Run only the trusted Markdown examples shipped with this source tree."""

import re
import sys
import types
from pathlib import Path


def run():
    assert __debug__
    root = Path(__file__).resolve().parent
    n = 0
    for path in [root / "README.md", *sorted((root / "docs").glob("*.md"))]:
        blocks = re.findall(r"^```python\n(.*?)^```$", path.read_text(), re.M | re.S)
        if not blocks:
            continue
        module = types.ModuleType("handbook_examples")
        sys.modules[module.__name__] = module
        for index, block in enumerate(blocks, 1):
            exec(compile(block, f"{path.name} example {index}", "exec"), vars(module))
            if "if __name__" in block:
                module.run_orders()
        n += len(blocks)
        print(path.name, len(blocks))
    assert n == 36, n


if __name__ == "__main__":
    run()
