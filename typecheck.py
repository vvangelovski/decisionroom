from decimal import Decimal

from decisionroom.dsl import Rules, boolean, money

cost = money("cost", Decimal("0"), Decimal("9999"))
flag = boolean("urgent")
policy = (
    Rules("jobs", 1, cost, flag)
    .when("Review", cost >= Decimal("750"), flag.is_(True), then="review")
    .when("Default", then="ok")
    .build()
)
