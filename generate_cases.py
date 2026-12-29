import json
from pathlib import Path

from decisionroom import Matrix
from decisionroom.examples import example

folder = Path("generated")
folder.mkdir(exist_ok=True)
data = {}
for domain in ["maintenance", "procurement"]:
    policy = Matrix(example(domain)).publish()
    suite = policy.generate_tests()
    data[domain] = {"initial": suite.mutations(), "coverage": suite.coverage()}
    suite.strengthen()
    data[domain].update(final=suite.mutations(), strengthened=suite.coverage())
    (folder / f"test_{domain}.py").write_text(suite.export_pytest())
Path("mutations.json").write_text(json.dumps(data, indent=2))
