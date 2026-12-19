"""Pairwise loss of access. All hypothetical comparisons retain the original decision."""
from itertools import combinations
from unittest import TestCase

from .case_cli import evaluate_case, PINS
from .compute import digest
from .evidence import packaged
from .inspection import packet
from .io import dump
from .linked_tests import example
from .review_case import review
from .scope_tests import attest

SCENARIOS = {
    "backup": ("carrier", "depot"), "roster_log": ("roster", "carrier"),
    "amount_both": ("published", "sales"), "lost_rule": ("terms", "depot"),
    "either": ("carrier", "depot"), "named": ("carrier", "depot"),
    "inspect_amount": ("published", "sales"), "both_late": ("carrier", "depot"),
    "late_missing": ("sales", "published"), "late_and_rule": ("carrier", "terms"),
    "conflict": ("carrier", "depot"), "conflict_stays": ("sales", "published"),
    "dual": ("carrier", "depot"), "copies": ("carrier", "depot"),
    "copy_pair": ("carrier", "depot"), "independent_failure": ("carrier", "depot"),
}


def matter(name):
    origin = ("late" if name in ("late_missing", "late_and_rule") else
              "conflict" if name in ("conflict", "conflict_stays") else "backup")
    case = example(origin)
    data = {}
    if name in ("either", "named", "inspect_amount"):
        either = name == "either"
        question = "Use either full log" if either else "Inspect the whole depot log"
        proof = [["carrier"], ["depot"]] if either else [["depot"]]
        check = case["checks"][1]
        case["user"] = [dict(id="U1", text=question, criterion=check["criterion"], maps_to=check["id"], evidence=proof)]
    if name == "both_late":
        data["certified.csv"] = data["parallel.csv"] = packaged("depot.csv")
    if name in ("dual", "copy_pair"):
        case["checks"][1]["confirmations"] = 2
    if name == "dual":
        attest(case, "carrier", "depot")
    if name in ("copies", "copy_pair"):
        case["sources"]["depot"].update(standing="copy", parents=["carrier"])
    if name == "independent_failure":
        data["claim.csv"] = packaged("claim.csv").replace(b"2000.00", b"2010.00")
    for r in case["sources"].values():
        if r.get("file") in data:
            r["sha256"] = digest(data[r["file"]])
    return dump(case).encode(), data


def execute(name):
    raw, data = matter(name)
    opened = set()

    def once(key):
        if key in opened:
            raise AssertionError("Reopened a source")
        opened.add(key)
        return data[key] if key in data else packaged(key)

    return review(raw, digest(raw), once, pair_loss=True)


def observe(name):
    out = execute(name)
    left, right = SCENARIOS[name]
    results = out["sensitivity"]
    singles = {r["source"]: r for r in results["rows"]}
    pair = next(r for r in results["pairs"]["rows"] if r["sources"] == sorted([left, right]))
    return dict(original=out["finding"], left=singles[left]["finding"], right=singles[right]["finding"],
                both=pair["finding"], work=pair["procedures"], new_pair=pair["finding_only_together"],
                new_work=pair["work_only_together"])

class PairTests(TestCase):
    def test_two_backups_not_individually_decisive(self):
        q = execute("backup")
        res = q["sensitivity"]
        self.assertEqual(q["verdict"], "PASS")
        self.assertEqual(res["tested"], 6)
        self.assertEqual(res["pairs"]["tested"], 15)
        self.assertEqual(res["pairs"]["finding_only_together"], [["carrier", "depot"]])
        self.assertEqual(res["pairs"]["work_only_together"], [])
        pages = packet(q, (dump(q, pretty=True) + "\n").encode())["sheets"]
        sheet = next(p for p in pages if p["name"] == "Joint loss")
        self.assertEqual(len(sheet["rows"]), 16)
        self.assertEqual(sheet["rows"][1][:7], ["carrier", "depot", "PASS", "PASS", "HOLD", "Yes", "No"])

    def test_request_and_outcome(self):
        for name in SCENARIOS:
            with self.subTest(name=name):
                r = observe(name)
                self.assertEqual(r["new_pair"], name in ("backup", "either", "named", "both_late"))
                self.assertEqual(r["new_work"], name == "either")
        self.assertEqual(observe("conflict")["original"], "CONFLICT")
        self.assertEqual(observe("late_missing")["both"], "FAIL")
        self.assertEqual(observe("independent_failure")["both"], "FAIL")

    def test_complete_coverage_without_new_clearances(self):
        for label in PINS:
            before = evaluate_case(label, sensitivity=True)
            trial = evaluate_case(label, pair_loss=True)
            extra = trial["sensitivity"].pop("pairs")
            self.assertEqual(trial, before)
            singles = {r["source"]: r for r in before["sensitivity"]["rows"]}
            pairs = list(combinations(sorted(singles), 2))
            self.assertEqual(extra["tested"], len(pairs))
            self.assertEqual(pairs, [tuple(r["sources"]) for r in extra["rows"]])
            self.assertNotIn("verdict", extra)
            for row in extra["rows"]:
                self.assertNotIn("verdict", row)
                first, second = [singles[x] for x in row["sources"]]
                self.assertEqual(set(row["withheld"]), set(first["withheld"]) | set(second["withheld"]))
                if set(first["withheld"]) >= set(second["withheld"]):
                    self.assertEqual(row["finding"], first["finding"])
                for field in ("finding", "work"):
                    flag = field + "_changes"
                    self.assertEqual(row[field + "_only_together"],
                                     row[flag] and not first[flag] and not second[flag])

    def test_reject_size_before_simulated_evaluation(self):
        from types import SimpleNamespace
        from .dependence import test_loss
        fake = SimpleNamespace(raw={str(i): b"x" for i in range(25)})
        with self.assertRaisesRegex(ValueError, "24 available"):
            test_loss({}, fake, self.fail, pairs=True)
        with self.assertRaisesRegex(ValueError, "complete review"):
            evaluate_case("@late", plan_only=True, pair_loss=True)

    def test_no_approved_digest_no_read(self):
        raw, _ = matter("backup")
        result = review(raw, "0" * 64, self.fail, pair_loss=True)
        self.assertEqual(result["verdict"], "HOLD")
        self.assertNotIn("sensitivity", result)

    def test_no_parent_recovery(self):
        result = execute("copies")["sensitivity"]
        both = next(r for r in result["pairs"]["rows"] if r["sources"] == ["carrier", "depot"])
        self.assertEqual(both["withheld"], ["carrier", "depot"])
        self.assertEqual(both["single_findings"], ["HOLD", "PASS"])
        self.assertFalse(both["finding_only_together"])

