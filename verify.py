"""Verify a local distribution. No downloads, credentials or remote writes."""

import argparse
import re
import subprocess
import sys
from pathlib import Path


def run(*args):
    subprocess.run(args, check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lab", action="store_true")
    args = parser.parse_args()
    py = sys.executable
    for md in [Path("README.md"), *Path("docs").glob("*.md")]:
        for target in re.findall(r"\]\(([^)]*\.md)\)", md.read_text()):
            target = target.removeprefix(
                "https://github.com/vvangelovski/decisionroom/blob/main/"
            )
            if not (md.parent / target).is_file():
                raise ValueError(target)
    run(py, "-S", "-m", "unittest", "discover")
    run(py, "-S", "tutorial.py")
    if sys.version_info[:2] == (3, 12):
        run(py, "-S", "signatures.py", "--check")
    if args.lab:
        run("ruff", "check", ".")
        run("ruff", "format", "--check", ".")
        run(py, "-m", "mypy", "--strict", "decisionroom")
        run(py, "typing_checks.py")
        run(py, "-m", "pytest", "-q")
        run(py, "-S", "scenarios.py")
        run(py, "-S", "symbolic.py")


if __name__ == "__main__":
    main()
