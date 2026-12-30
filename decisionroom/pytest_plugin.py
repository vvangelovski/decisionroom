"""Opt in with pytest -p decisionroom.pytest_plugin."""

from collections.abc import Callable, Iterable
from importlib import import_module
from typing import Protocol, runtime_checkable

from .matrix import Matrix, Record

type Cases = Iterable[tuple[object, object]]


class Builder(Protocol):
    def __call__(self, doc: Record, cases: Cases = ()) -> Matrix: ...


@runtime_checkable
class _FixtureAPI(Protocol):
    def fixture(self, factory: Callable[[], Builder], /) -> object: ...


pytest: object = import_module("pytest")
if not isinstance(pytest, _FixtureAPI):
    raise TypeError("Expected pytest.fixture")


@pytest.fixture
def checked_policy() -> Builder:
    def build(doc: Record, cases: Cases = ()) -> Matrix:
        policy = Matrix(doc).publish()
        failures = policy.verify_cases(cases)
        assert not failures, failures
        return policy

    return build
