"""Behavior checks for the synthetic examples and for incomplete or hostile-to-assumptions inputs."""
import csv
from copy import deepcopy
from itertools import product
from random import Random
import unittest

from .io import resource, parse
from .example import make_trace
from .review import grade
from .match import compare
from .replay import observation, diagnose


class Alignment(unittest.TestCase):
    def setUp(self):
        self.src = resource("source.csv")
        self.good = resource("control.csv")
        self.header = "id,amount,unit,label\n"

    def test_reordered_rows_and_scale(self):
        a = compare(self.src, self.good)
        self.assertEqual(a["verdict"], "PASS")
        self.assertEqual(a["excluded"][0]["id"], "E")

    def test_hidden_by_totals(self):
        a = compare(self.src, resource("report.csv"))
        self.assertTrue(a["totals_agree"])
        self.assertEqual(a["verdict"], "FAIL")
        self.assertEqual([(x["id"], x["issue"]) for x in a["issues"]],
                         [("B", "duplicate_report_key"), ("D", "missing_id")])

    def test_all_256_assignments(self):
        rows = {s[0]: s for s in self.good.splitlines()[1:]}
        hidden = invalid = 0
        for order in product("ABCD", repeat=4):
            table = self.header + "\n".join(rows[x] for x in order)
            want = len(set(order)) == 4
            result = compare(self.src, table)
            self.assertEqual(result["verdict"], "PASS" if want else "FAIL")
            invalid += not want
            hidden += not want and result["totals_agree"]
        self.assertEqual((invalid, hidden), (232, 24))

    def test_data_gaps(self):
        for blank in (",,USD,Hardware", ",100.00,,Hardware"):
            result = compare(self.src, self.good.replace(",100.00,USD,Hardware", blank))
            self.assertEqual(result["verdict"], "HOLD")
            self.assertIsNone(result["totals_agree"])

    def test_missing_is_not_zero(self):
        left = self.header+"A,0,USD,Field\n"
        self.assertEqual(compare(left, left)["verdict"], "PASS")
        self.assertEqual(compare(left, left.replace(",0,", ",,"))["verdict"], "HOLD")

    def test_each_visual_rule(self):
        for old, new, issue in [("Shipping", "", "blank_report_label"),
                                ("Shipping", "Return", "label_mismatch"),
                                ("20,USD,Shipping", "20,EUR,Shipping", "unit_mismatch"),
                                ("100.00", "99.99", "amount_mismatch"),
                                ("D,20", "F,20", "unexpected_id")]:
            result = compare(self.src, self.good.replace(old, new))
            self.assertEqual(result["verdict"], "FAIL")
            self.assertIn(issue, [x["issue"] for x in result["issues"]])

    def test_excluded_appears(self):
        result = compare(self.src, self.good + "E,7,USD,Test\n")
        self.assertEqual(result["issues"][0]["issue"], "excluded_id_present")

    def test_duplicate_source(self):
        result = compare(self.src+"A,100,USD,Hardware,\n", self.good)
        self.assertEqual(result["verdict"], "HOLD")

    def test_no_evidence(self):
        self.assertEqual(compare(self.header, self.header)["verdict"], "HOLD")
        self.assertEqual(compare(self.header.strip()+",exclude_reason\nA,0,USD,Test,void\n",
                                 self.header)["verdict"], "HOLD")

    def test_csv_shape_and_nonfinite(self):
        for bad in (self.good.replace("100.00", "NaN"), self.good.replace("100.00", "1e100"),
                    self.good.replace("id,", "id,id,"), self.good.replace("A,100", " A,100"),
                    self.good.replace("D,20", ",20"), self.good + "no columns\n"):
            self.assertRaises((ValueError, csv.Error), compare, self.src, bad)

    def test_precision_and_separate_units(self):
        amount = "999999999999999999999999999999.123456789012"
        text = self.header + f"A,{amount},USD,X\nB,-0.01,EUR,Y\nC,0.01,USD,Z\n"
        totals = compare(text, text)["counts_and_amounts"]["source"]["totals"]
        self.assertEqual(totals["USD"], amount.replace(".123", ".133"))
        self.assertEqual(totals["EUR"], "-0.01")


class Trace(unittest.TestCase):
    def setUp(self):
        self.trace = make_trace()

    def test_first_error_and_two_separate_issues(self):
        r = diagnose(self.trace)
        self.assertEqual(r["first_observed_failure"], "convert")
        self.assertEqual([x["step"] for x in r["issues"]], ["convert", "receipt"])
        self.assertEqual([x["local"] for x in r["steps"]], ["FAIL", "PASS", "FAIL"])
        self.assertTrue(r["steps"][1]["earlier_failure"])
        self.assertEqual(r["final_check"], "FAIL")
        self.assertEqual(self.trace["steps"][1]["actual"], 5740)
        self.assertEqual(self.trace["final"]["expected"], ["USD 62.62"])

    def test_controls_do_not_inflate_replay_count(self):
        r = diagnose(self.trace)
        for issue in r["issues"]:
            repeat = issue["repeatability"]
            self.assertEqual((repeat["exact"], repeat["comparable"]), (12, 12))
            self.assertEqual(issue["state"], "known_issue")
            self.assertEqual(issue["root_cause"], "unconfirmed")
        self.assertEqual(12, len(r["issues"][0]["repeatability"]["attempts_by_result"]["changed_input_or_state"]))

    def test_seeded_run_and_state(self):
        self.assertEqual(self.trace, make_trace())
        self.assertEqual(sum(Random(seed).random() < .20 for seed in range(100)), 21)
        self.assertEqual(diagnose(make_trace(0))["steps"][-1]["local"], "PASS")
        self.assertEqual(len(diagnose(make_trace(0))["issues"]), 1)

    def test_no_replay(self):
        self.trace["replays"].clear()
        row = diagnose(self.trace)["issues"][0]
        self.assertEqual(row["state"], "open_observation")
        self.assertEqual(row["repeatability"]["status"], "no_comparable_replays")

    def test_partial_replication_and_different_error(self):
        first = self.trace["replays"][0]
        self.trace["replays"] = [first, dict(first, attempt="pass", actual=first["expected"]),
                                 dict(first, attempt="other", actual=0),
                                 dict(first, attempt="gap", actual=None),
                                 dict(first, attempt="rule", rule="other")]
        r = diagnose(self.trace)["issues"][0]["repeatability"]
        self.assertEqual((r["exact"], r["comparable"]), (1, 3))
        self.assertEqual(r["attempts_by_result"]["different_failure"], ["other"])
        self.assertEqual(r["status"], "reproduced_on_some_comparable_replays")
        self.trace["replays"].pop(0)
        self.assertEqual(diagnose(self.trace)["issues"][0]["repeatability"]["status"],
                         "not_reproduced_in_sample")

    def test_missing_previous_evidence(self):
        self.trace["order"].insert(0, "fetch")
        self.assertTrue(diagnose(self.trace)["issues"][0]["earlier_evidence_gap"])

    def test_clean_gap_and_final_only(self):
        a = {"step": "count", "actual": 1, "expected": 1, "input": [1], "rule": "length", "state": {}}
        b = dict(a, step="identity", input=1, rule="copy")
        case = {"case": "two", "version": "1", "order": ["count", "identity"],
                "steps": [a, b], "replays": [], "final": {"actual": 1, "expected": 1}}
        self.assertEqual(diagnose(case)["verdict"], "PASS")
        b["input"] = 2
        self.assertEqual(diagnose(case)["verdict"], "HOLD")
        b["input"] = 1
        case["final"]["expected"] = 2
        result = diagnose(case)
        self.assertEqual(result["verdict"], "FAIL")
        self.assertIsNone(result["first_observed_failure"])
        case["final"]["expected"] = None
        self.assertEqual(diagnose(case)["verdict"], "HOLD")

    def test_masked_process_failure(self):
        self.trace["final"]["expected"] = self.trace["final"]["actual"]
        r = diagnose(self.trace)
        self.assertEqual((r["final_check"], r["local_checks"], r["verdict"]), ("PASS", "FAIL", "FAIL"))

    def test_trace_validation(self):
        for change in ("out_of_order", "duplicate_attempt", "duplicate_step", "missing_state"):
            d = deepcopy(self.trace)
            if change == "out_of_order":
                d["steps"].reverse()
            if change == "duplicate_attempt":
                d["replays"].append(d["replays"][0])
            if change == "duplicate_step":
                d["steps"].append(d["steps"][0])
            if change == "missing_state":
                del d["steps"][0]["state"]
            self.assertRaises(ValueError, diagnose, d)

    def test_snapshot_before_mutation(self):
        original = [10]
        def append_bad(xs, state):
            xs.append(20)
            return xs
        row = observation("s", original, {}, "copy", append_bad, lambda x, s: x)
        original[0] = 100
        self.assertEqual(row["input"], [10])
        self.assertEqual(row["expected"], [10])
        self.assertEqual(row["actual"], [10, 20])


class Ledger(unittest.TestCase):
    def setUp(self):
        from .io import raw_resource
        self.source = raw_resource("source.csv")
        self.r = parse(resource("review.json"))

    def test_declared_plan(self):
        r = grade(self.r, self.source)
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(r["distinct_support_origins"], 2)
        self.assertTrue(r["limitations"])

    def test_skip_default_channels(self):
        self.r["checks"] = [x for x in self.r["checks"] if x.get("channel") != "erp"]
        self.assertEqual(grade(self.r, self.source)["verdict"], "HOLD")

    def test_conflict_retained(self):
        self.r["checks"][0]["status"] = "contradict"
        r = grade(self.r, self.source)
        self.assertEqual(r["verdict"], "CONFLICT")
        self.assertEqual(r["contradict"], ["document"])

    def test_source_lineage(self):
        self.r["rigor"] = "high"
        for row in self.r["checks"]:
            if "origin" in row:
                row["origin"] = "shared"
        self.assertEqual(grade(self.r, self.source)["verdict"], "HOLD")

    def test_uncertainty_and_skips(self):
        self.r["checks"][5]["status"] = "uncertain"
        self.assertEqual(grade(self.r, self.source)["verdict"], "HOLD")
        self.r["checks"][5]["status"] = "skip"
        self.r["required"].append("owner")
        self.assertEqual(grade(self.r, self.source)["verdict"], "HOLD")

    def test_proxy_cannot_rescue(self):
        self.r["proxy"]["indicator"] = "Credibility 100/100"
        for row in self.r["checks"]:
            row.pop("computed", None)
            row["status"] = "skip"
        self.assertEqual(grade(self.r, self.source)["verdict"], "HOLD")
        self.r["checks"][0]["status"] = "contradict"
        self.assertEqual(grade(self.r, self.source)["verdict"], "FAIL")

    def test_missing_source_or_invalid_label(self):
        for key in ("source", "result", "reason", "origin", "status"):
            r = deepcopy(self.r)
            r["checks"][0][key] = " "
            self.assertRaises(ValueError, grade, r)

    def test_malformed_json(self):
        for bad in ('{"expected":1,"expected":2}', '[NaN]', '[1e10000]', '[1e-99999]'):
            self.assertRaises(ValueError, parse, bad)


class IndependentProbes(unittest.TestCase):
    def test_keep_each_declared_exclusion(self):
        rows = resource("source.csv") + "E,7,USD,Test,Second exclusion\n"
        r = compare(rows, resource("control.csv"))
        self.assertEqual(r["verdict"], "HOLD")
        self.assertEqual([x["issue"] for x in r["issues"]], ["duplicate_source_key"])
        self.assertEqual([x["line"] for x in r["excluded"]], [6, 7])
        mixed = compare(resource("source.csv")+"B,99,USD,Test,void\n", resource("control.csv"))
        self.assertEqual(mixed["verdict"], "HOLD")
        self.assertEqual([r["id"] for r in mixed["excluded"]], ["B", "E"])

    def test_failing_replays_after_pass(self):
        tr = parse(resource("trace.json"))
        tr["steps"][0]["actual"] = tr["final"]["actual"] = 8
        r = diagnose(tr)
        self.assertEqual((r["local_checks"], r["final_check"], r["replay_check"]), ("PASS", "PASS", "FAIL"))
        self.assertIsNone(r["first_observed_failure"])
        self.assertEqual(r["steps"][0]["replays"]["failures"], 3)
        issue = r["replay_only_issues"][0]
        self.assertEqual(issue["state"], "known_issue")
        self.assertEqual(issue["repeatability"]["exact"], 2)
        self.assertEqual(issue["repeatability"]["comparable"], 2)
        tr["replays"][1]["actual"] = 8
        issue = diagnose(tr)["replay_only_issues"][0]
        self.assertEqual(issue["repeatability"]["exact"], 1)
        self.assertEqual(issue["repeatability"]["comparable"], 2)

    def test_unknown_initial_actual_preserves_replays(self):
        tr = parse(resource("trace.json"))
        tr["steps"][0]["actual"] = tr["final"]["actual"] = None
        r = diagnose(tr)
        self.assertEqual(r["local_checks"], "HOLD")
        self.assertEqual(r["replay_check"], "FAIL")
        self.assertEqual(r["replay_only_issues"][0]["state"], "known_issue")

    def test_changed_controls_and_missing_state(self):
        tr = parse(resource("trace.json"))
        tr["steps"][0]["actual"] = tr["final"]["actual"] = 8
        for x in tr["replays"]:
            x["state"]["seed"] = 4
        r = diagnose(tr)
        self.assertEqual((r["verdict"], r["replay_check"]), ("PASS", "UNTESTED"))
        self.assertEqual(r["replay_only_issues"], [])
        tr["replays"][0]["state"]["seed"] = None
        r = diagnose(tr)
        self.assertEqual(r["replay_check"], "HOLD")
        groups = r["steps"][0]["replays"]["attempts_by_result"]
        self.assertEqual(groups["unknown"], ["0"])
        self.assertEqual(groups["changed_input_or_state"], ["1", "2"])

    def test_replay_mutation_does_not_change_snapshot(self):
        d = parse(resource("trace.json"))
        r = diagnose(d)
        d["steps"][0]["actual"] = 8
        self.assertEqual(r["issues"][0]["snapshot"]["actual"], 7)

    def test_reject_non_json_adapter_values(self):
        for val in ((None,), {1: "key"}, {3, 4}, float("nan")):
            self.assertRaises(ValueError, observation, "s", 4, {}, "copy", lambda x, s: val, lambda x, s: val)

    def test_lossy_token(self):
        self.assertRaises(ValueError, parse, '{"expected":0.1,"actual":0.10000000000000001}')
        self.assertEqual(parse('[0.1,0.10]'), [0.1, 0.1])

    def test_required_channel_is_binding(self):
        r = parse(resource("review.json"))
        r["required_channels"] = ["erp"]
        self.assertIn("Required channel lacks support erp", grade(r)["gaps"])
        self.assertEqual(grade(r)["verdict"], "HOLD")
        r["required_channels"] = ["invented"]
        self.assertRaises(ValueError, grade, r)

    def test_demo_detects_drift(self):
        from . import cli
        from contextlib import redirect_stdout
        from unittest.mock import patch
        import io
        def drift(name):
            return resource(name).replace("A,100", "A,102") if name.endswith(".csv") else resource(name)
        buf = io.StringIO()
        with patch.object(cli, "resource", drift), redirect_stdout(buf):
            self.assertEqual(cli.demo(), 1)
        self.assertIn("USD 122", buf.getvalue())
        self.assertIn("Net value claim   FAIL", buf.getvalue())

    def test_demo_detects_population_drift(self):
        from . import cli
        from contextlib import redirect_stdout
        from unittest.mock import patch
        import io
        def drift(name):
            return resource(name).replace("A,100", "F,100") if name.endswith(".csv") else resource(name)
        buf = io.StringIO()
        with patch.object(cli, "resource", drift), redirect_stdout(buf):
            self.assertEqual(cli.demo(), 1)
        self.assertIn("Net value claim   FAIL", buf.getvalue())

    def test_exponent_beyond_decimal_limit(self):
        self.assertRaises(ValueError, parse, "[1e-999999999999999999999999999]")
