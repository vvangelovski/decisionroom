import pytest

from decisionroom import Matrix

POLICY = Matrix(
    {
        "domain": "procurement",
        "fields": {
            "amount": {"max": "99999999.99", "min": "0.00", "scale": 2, "type": "decimal"},
            "bids": {"max": 100, "min": 0, "type": "integer"},
            "due": {"max": "2035-12-31", "min": "2020-01-01", "type": "date"},
            "high": {"type": "boolean"},
            "supplier": {"choices": ["new", "local", "approved"], "type": "category"},
        },
        "mode": "first",
        "rules": [
            {"name": "Immediate review", "then": "director", "when": [["high", "==", True]]},
            {
                "name": "Exposure",
                "then": "director",
                "when": [["supplier", "==", "new"], ["bids", "<", 2]],
            },
            {"name": "Threshold", "then": "finance", "when": [["amount", ">=", "2000.00"]]},
            {"name": "Overdue", "then": "finance", "when": [["due", "<", "2026-01-01"]]},
            {"name": "Standard", "then": "manager", "when": []},
        ],
        "version": 3,
    }
).publish()
CASES = [
    (
        {"amount": "0.00", "bids": 0, "due": "2020-01-01", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "0.00", "bids": 0, "due": "2020-01-01", "high": False, "supplier": "local"},
        "finance",
    ),
    (
        {
            "amount": "0.00",
            "bids": 0,
            "due": "2020-01-01",
            "high": False,
            "supplier": "approved",
        },
        "finance",
    ),
    (
        {"amount": "0.00", "bids": 0, "due": "2020-01-01", "high": True, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "0.00", "bids": 0, "due": "2020-01-02", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "0.00", "bids": 0, "due": "2025-12-31", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "0.00", "bids": 0, "due": "2026-01-01", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "0.00", "bids": 0, "due": "2026-01-01", "high": False, "supplier": "local"},
        "manager",
    ),
    (
        {"amount": "0.00", "bids": 0, "due": "2026-01-02", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "0.00", "bids": 0, "due": "2026-01-03", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "0.00", "bids": 0, "due": "2035-12-30", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "0.00", "bids": 0, "due": "2035-12-31", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "0.00", "bids": 1, "due": "2020-01-01", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "0.00", "bids": 2, "due": "2020-01-01", "high": False, "supplier": "new"},
        "finance",
    ),
    (
        {"amount": "0.00", "bids": 3, "due": "2020-01-01", "high": False, "supplier": "new"},
        "finance",
    ),
    (
        {"amount": "0.00", "bids": 4, "due": "2020-01-01", "high": False, "supplier": "new"},
        "finance",
    ),
    (
        {"amount": "0.00", "bids": 99, "due": "2020-01-01", "high": False, "supplier": "new"},
        "finance",
    ),
    (
        {"amount": "0.00", "bids": 100, "due": "2020-01-01", "high": False, "supplier": "new"},
        "finance",
    ),
    (
        {"amount": "0.01", "bids": 0, "due": "2020-01-01", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "1999.99", "bids": 0, "due": "2020-01-01", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "2000.00", "bids": 0, "due": "2020-01-01", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {
            "amount": "2000.00",
            "bids": 0,
            "due": "2020-01-01",
            "high": False,
            "supplier": "local",
        },
        "finance",
    ),
    (
        {"amount": "2000.01", "bids": 0, "due": "2020-01-01", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "2000.02", "bids": 0, "due": "2020-01-01", "high": False, "supplier": "new"},
        "director",
    ),
    (
        {
            "amount": "99999999.98",
            "bids": 0,
            "due": "2020-01-01",
            "high": False,
            "supplier": "new",
        },
        "director",
    ),
    (
        {
            "amount": "99999999.99",
            "bids": 0,
            "due": "2020-01-01",
            "high": False,
            "supplier": "new",
        },
        "director",
    ),
    (
        {"amount": "0.00", "bids": 2, "due": "2020-01-01", "high": True, "supplier": "new"},
        "director",
    ),
    (
        {"amount": "2000.00", "bids": 2, "due": "2026-01-01", "high": False, "supplier": "new"},
        "finance",
    ),
]


@pytest.mark.parametrize("facts, expected", CASES)
def test_policy(facts, expected):
    assert POLICY.evaluate(facts) == expected
