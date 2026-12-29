# Contributing to Decisionroom

Use Python 3.12 or newer. The core runs with the standard library alone. Start with `python -S verify.py` in the repository root. It runs the standalone suite and the executable handbook. Python 3.12 also checks the generated signatures.

## Run the full development checks

Use a fresh virtual environment with Python 3.12 for the reference checks.

```sh
python -m pip install -r requirements-dev.txt
python verify.py --lab
python -m coverage run --branch --source=decisionroom -m pytest -q
python -m coverage report --fail-under=98 --precision=2
python -m build
```

The scenario and symbolic probes overwrite local timing files. Review changes before committing. Keep machine-specific measurements out of unrelated patches. See [the benchmark report](REPORT.md) for the optional competitor environments.

## Change a policy or API

Add a regression test and an independent expected result. Update the relevant Markdown chapter and run its examples. Rebuild generated files from trusted source in the repository root.

```sh
python -S signatures.py
python -S generate_cases.py
ruff format generated
python make_guide.py
python -S verify.py
ruff check .
ruff format --check .
```

For browser checks install Playwright with `python -m pip install playwright` and `python -m playwright install chromium`. Run `python handbook_test.py`. Start `python -m decisionroom studio` in another terminal before running `python browser_test.py`.

CI checks the package on Python 3.12 through 3.15, including a free-threaded build. It also builds a wheel from the source distribution and tests it outside the checkout.
