"""Opt in with pytest -p decisionroom.pytest_plugin."""

import pytest

from .matrix import Matrix


@pytest.fixture
def checked_policy():
    def build(doc, cases=()):
        policy = Matrix(doc).publish()
        failures = policy.verify_cases(cases)
        assert not failures, failures
        return policy

    return build
