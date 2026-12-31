from collections import Counter
from dataclasses import replace
from unittest import TestCase

from decisionroom.examples import example
from research.policy.test_minimum import fallback, trap, wide

from .fixtures import boundaries, failures, generate
from .mutants import Finding, census, query_census, strengthen
from .test_choices import base


class Generation(TestCase):
    def test_examples(self) -> None:
        for domain, money, dates, category, values in (
            ("maintenance", "cost", "inspection", "asset", ("749.99", "750.00", "750.01")),
            ("procurement", "amount", "due", "supplier", ("1999.99", "2000.00", "2000.01")),
        ):
            axes = boundaries(domain)
            self.assertEqual(axes[money], values)
            self.assertEqual(axes[dates], ("2025-12-31", "2026-01-01", "2026-01-02"))
            doc = example(domain)
            self.assertEqual(list(axes[category]), doc["fields"][category]["choices"])
            cases = generate(domain)
            self.assertEqual(cases, generate(domain))
            self.assertEqual(len(cases), 15)
            self.assertEqual(len({tuple(sorted(c.facts.items())) for c in cases}), 15)
            self.assertEqual(sum(len(c.facts) == 4 for c in cases), 5)
            self.assertEqual(failures(doc, cases), ())
            doc["rules"][2]["when"][0][1] = ">"
            bad = failures(doc, cases)
            self.assertEqual([cases[i].facts[money] for i in bad], [values[1]])

    def test_mutations(self) -> None:
        before = census(trap, ((0,),))
        self.assertEqual(
            Counter(x.status for x in before.values()), {"surviving": 11, "equivalent": 12}
        )
        self.assertEqual(before["term/2/0/<=/2"], Finding("surviving", (2,)))
        self.assertEqual(census(trap, ((0,),), 1)["term/2/0/<=/2"].status, "inconclusive")
        strong = strengthen(trap, ((0,),))
        self.assertEqual(strong, ((0,), (2,)))
        self.assertEqual(
            Counter(x.status for x in census(trap, strong).values()),
            {"killed": 11, "equivalent": 12},
        )
        self.assertEqual(census(trap, ((1,),), audit=True)["order/2"].status, "killed")
        t = replace(trap, rows=(wide, fallback))
        self.assertEqual(census(t, ((0,),))["order/1"], Finding("killed", (0,)))

    def test_constraints(self) -> None:
        start = (0, 0, 0, 0)
        self.assertEqual(set(query_census(base, (start,)).values()), {Finding("killed", start)})
        self.assertEqual(len(query_census(base, (), 0)), 8)
        self.assertEqual(set(query_census(base, (), 0).values()), {Finding("inconclusive")})
        first = query_census(base, ())
        self.assertEqual(set(first.values()), {Finding("surviving", start)})
