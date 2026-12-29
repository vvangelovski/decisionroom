"""Run strict mypy on the public builder and verify rejected misuse."""

import subprocess
import sys
from pathlib import Path

cmd = [sys.executable, "-m", "mypy", "--strict", "--follow-imports=silent"]
subprocess.run([*cmd, "typecheck.py", "decisionroom/dsl.py"], check=True)
bad = Path("typecheck.py").read_text() + '\ncost >= "750"\nflag.is_(1)\n'
run = subprocess.run([*cmd, "-c", bad], capture_output=True, text=True)
assert run.returncode == 1 and "[operator]" in run.stdout and "[arg-type]" in run.stdout, (
    run.stdout
)
print("Both type mismatches rejected")
