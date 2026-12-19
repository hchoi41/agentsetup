"""The actionable evidence must come from the same input and rule that decided the check."""
from unittest import TestCase

from .brief import brief
from .case_cli import evaluate_case
from .explain import clock
from .io import dump
from .linked_tests import example, mutated, packaged
from .scope_tests import single, scenario


class ExplainTests(TestCase):
    def test_displayed_and_computed_gap(self):
        for name, gap in (("@clean", "0"), ("@report", "400")):
            r = evaluate_case(name)
            card = r["evidence_cards"][0]
            self.assertEqual(card["difference"], gap)
            self.assertIn("ledger.csv", brief(r))
            self.assertIn("2000.00 USD", card["text"])
        self.assertIn("statement.csv", r["next"])

    def test_human_clock_and_witness_lines(self):
        self.assertEqual((clock("0"), clock("1439")), ("00:00 UTC", "23:59 UTC"))
        r = evaluate_case("@late")
        fact = r["evidence_cards"][-1]
        self.assertEqual(fact["locations"], ["switched.csv line 2", "roster.csv line 2"])
        self.assertEqual((fact["distance_minutes"], fact["nearest_passing_minute"]), (40, 619))
        for text in ("10:59 UTC", "before 10:20 UTC", "10:19 UTC"):
            self.assertIn(text, brief(r))
        unreviewed = scenario("unreviewed")
        self.assertIn("switched.csv", unreviewed["next"])
        self.assertIn("service", unreviewed["headline"])

    def test_other_operators_and_day_limits(self):
        c = single(kind="every")
        for op, value, limit, wanted in (("le", "621", "620", 620), ("gt", "620", "620", 621),
                                       ("ge", "619", "620", 620), ("eq", "619", "620", 620),
                                       ("lt", "0", "0", None), ("gt", "1439", "1439", None)):
            reg = example("register")
            reg["rules"][1]["test"] = {"op": op}
            r = mutated(c, {"register.json": dump(reg).encode(),
                            "roster.csv": packaged("roster.csv").replace(b",620,", ("," + limit + ",").encode()),
                            "certified.csv": packaged("certified.csv").replace(b",619,", ("," + value + ",").encode())})
            fact = r["evidence_cards"][0]
            self.assertEqual(fact["nearest_passing_minute"] if wanted is not None else fact.get("nearest_passing_minute"), wanted)
            if wanted is None:
                self.assertIn("No minute", fact["boundary"])

    def test_no_unconfirmed_witness_or_counterfactual(self):
        for name in ("@partial", "@policies", "@conflict", "@two"):
            self.assertNotIn("boundary", evaluate_case(name)["evidence_cards"][-1])
