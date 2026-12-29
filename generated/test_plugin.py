import pytest

from decisionroom.examples import cases, example

pytest_plugins = ["decisionroom.pytest_plugin"]


@pytest.mark.parametrize("domain", ["maintenance", "procurement"])
def test_check(checked_policy, domain):
    doc = example(domain)
    facts = next(cases(domain))
    assert checked_policy(doc).evaluate(facts)
    with pytest.raises(AssertionError):
        checked_policy(doc, [(facts, "bad")])
