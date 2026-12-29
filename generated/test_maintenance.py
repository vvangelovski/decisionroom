import pytest

from decisionroom import Matrix

POLICY = Matrix(
    {
        "domain": "maintenance",
        "fields": {
            "asset": {"choices": ["press", "pump", "motor"], "type": "category"},
            "cost": {"max": "99999999.99", "min": "0.00", "scale": 2, "type": "decimal"},
            "inspection": {"max": "2035-12-31", "min": "2020-01-01", "type": "date"},
            "repairs": {"max": 100, "min": 0, "type": "integer"},
            "urgent": {"type": "boolean"},
        },
        "mode": "first",
        "rules": [
            {"name": "Immediate review", "then": "safety", "when": [["urgent", "==", True]]},
            {
                "name": "Exposure",
                "then": "safety",
                "when": [["asset", "==", "press"], ["repairs", ">=", 2]],
            },
            {"name": "Threshold", "then": "quality", "when": [["cost", ">=", "750.00"]]},
            {"name": "Overdue", "then": "quality", "when": [["inspection", "<", "2026-01-01"]]},
            {"name": "Standard", "then": "manager", "when": []},
        ],
        "version": 3,
    }
).publish()
CASES = [
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": True,
        },
        "safety",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2020-01-01",
            "repairs": 1,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2020-01-01",
            "repairs": 2,
            "urgent": False,
        },
        "safety",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2020-01-01",
            "repairs": 3,
            "urgent": False,
        },
        "safety",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2020-01-01",
            "repairs": 4,
            "urgent": False,
        },
        "safety",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2020-01-01",
            "repairs": 99,
            "urgent": False,
        },
        "safety",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2020-01-01",
            "repairs": 100,
            "urgent": False,
        },
        "safety",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2020-01-02",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2025-12-31",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2026-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "manager",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2026-01-02",
            "repairs": 0,
            "urgent": False,
        },
        "manager",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2026-01-03",
            "repairs": 0,
            "urgent": False,
        },
        "manager",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2035-12-30",
            "repairs": 0,
            "urgent": False,
        },
        "manager",
    ),
    (
        {
            "asset": "press",
            "cost": "0.00",
            "inspection": "2035-12-31",
            "repairs": 0,
            "urgent": False,
        },
        "manager",
    ),
    (
        {
            "asset": "press",
            "cost": "0.01",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "749.99",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "750.00",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "750.01",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "750.02",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "99999999.98",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "99999999.99",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "pump",
            "cost": "0.00",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "motor",
            "cost": "0.00",
            "inspection": "2020-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
    (
        {
            "asset": "press",
            "cost": "750.00",
            "inspection": "2026-01-01",
            "repairs": 0,
            "urgent": False,
        },
        "quality",
    ),
]


@pytest.mark.parametrize("facts, expected", CASES)
def test_policy(facts, expected):
    assert POLICY.evaluate(facts) == expected
