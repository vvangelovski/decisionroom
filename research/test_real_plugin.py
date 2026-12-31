"""Exercise the opt-in fixture through pytest's real plugin loader."""

import pytest

from test_policy_types import sample

pytest_plugins = ("decisionroom.pytest_plugin",)


def test_checked_policy(checked_policy):
    policy = checked_policy(sample().document, [({"x": 1}, 7)])
    assert policy.evaluate({"x": 0}) == 0
    with pytest.raises(AssertionError):
        checked_policy(sample().document, [({"x": 1}, True)])
