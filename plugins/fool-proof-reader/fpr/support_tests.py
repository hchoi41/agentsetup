"""Test the boundary between locating files, opening them, citing them and proving the claim."""
from unittest import TestCase
from .claims import plan
from .io import parse, resource
from .linked_tests import cli
from .support import access


class CoverageControl(TestCase):
    def setUp(self):
        self.packet = parse(resource("close-plan.json"))
        self.p = plan(self.packet, {"procedure": "Indexed only", "activity": "Indexed only"})

    def test_locator_cannot_cover_a_missing_citation(self):
        self.assertFalse(self.p["checks_with_gaps"])
        a = access(self.p, budget=2, opened=["activity", "rates"], cited=["activity"])
        self.assertEqual(a["controls"], "BLOCKED")
        self.assertEqual(a["missing_for_claim"], {"claim:authority": [["procedure"]]})
        self.assertEqual(a["opened_outside_plan"], ["rates"])
        self.assertNotIn("verdict", a)

    def test_access_is_not_sufficient(self):
        a = access(self.p, opened=["procedure", "activity"], cited=["activity"])
        self.assertEqual(a["controls"], "BLOCKED")
        self.assertFalse(a["citations_without_access"])
        b = access(self.p, opened=["activity"], cited=["activity", "procedure"])
        self.assertEqual(b["citations_without_access"], ["procedure"])
        self.assertEqual(b["controls"], "BLOCKED")

    def test_procedure_limits(self):
        p = plan(self.packet, {}, [{"id": "U1", "text": "Inspect the bank bulletin.", "evidence": [["rates"]]}])
        r = access(p, budget=2, opened=["procedure", "activity"], cited=["procedure", "activity"])
        self.assertEqual([r[k]["minimum"] for k in ("claim", "combined")], [2, 3])
        self.assertEqual(r["claim_records"], "COVERED")
        self.assertEqual(r["controls"], "BLOCKED")
        self.assertIn("request:U1", r["missing_for_requests"])

    def test_access_input_and_limits(self):
        for a in [dict(budget=-1), dict(budget=True), dict(opened=[]), dict(cited=["A"]),
                  dict(opened=["A", "A"], cited=[]), dict(opened=[], cited=[2])]:
            with self.assertRaises(ValueError):
                access(self.p, **a)
        self.assertEqual(access(self.p, budget=0)["combined"]["budget_fit"], "NO")
        self.assertNotIn("controls", access(self.p, budget=2))
        self.assertEqual(access(self.p, opened=[], cited=[])["controls"], "BLOCKED")

    def test_exit_status_and_freeze(self):
        args = ("decompose", "@close", "--budget", "2")
        code, text = cli(*args)
        pin = parse(text)["plan_sha256"]
        self.assertEqual(code, 0)
        code, text = cli(*args, "--frozen", pin, "--opened", "rates", "activity", "--cited", "activity")
        self.assertEqual(code, 2)
        self.assertEqual(parse(text)["support"]["controls"], "BLOCKED")
        code, text = cli(*args, "--frozen", pin, "--opened", "procedure", "activity",
                         "--cited", "activity", "procedure")
        self.assertEqual(code, 0)
        self.assertEqual(parse(text)["support"]["controls"], "COVERED")
        self.assertNotIn("verdict", parse(text))
        self.assertEqual(cli(*args, "--frozen", "0" * 64)[0], 3)
        self.assertEqual(cli(*args, "--opened")[0], 3)
