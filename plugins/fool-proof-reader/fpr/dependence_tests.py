"""The optional access-loss diagnostic can never edit a finding or cause a new evidence read."""
from copy import deepcopy
from unittest import TestCase

from .case_cli import evaluate_case, PINS
from .compute import digest
from .evidence import packaged
from .inspection import packet
from .io import dump
from .linked_tests import example
from .review_case import review


class LossTests(TestCase):
    def test_does_not_change_any_actual_finding(self):
        for name in PINS:
            before = evaluate_case(name)
            trial = evaluate_case(name, sensitivity=True)
            data = packet(trial, (dump(trial, pretty=True) + "\n").encode())
            result = trial.pop("sensitivity")
            self.assertEqual(before, trial, name)
            self.assertEqual(sorted(r["id"] for r in before["sources"] if r["status"] == "READY"),
                             [r["source"] for r in result["rows"]], name)
            self.assertNotIn("verdict", result)
            self.assertTrue(all("verdict" not in r for r in result["rows"]))
            self.assertEqual(result["tested"], len(result["rows"]))
            self.assertEqual(bool(result["tested"]), any(s["name"] == "Sensitivity" for s in data["sheets"]))

    def test_fixed_original_and_single_read_per_file(self):
        for name in ("late", "cause", "two", "procedure", "conflict", "copies", "policies"):
            case = example(name)
            raw = dump(case).encode()
            seen = set()

            def once(p):
                self.assertNotIn(p, seen)
                seen.add(p)
                return packaged(p)

            out = review(raw, digest(raw), once, sensitivity=True)
            self.assertEqual(seen, {x["file"] for x in case["sources"].values() if "file" in x})
            self.assertEqual(out["case_sha256"], digest(raw))
            self.assertEqual(out["verdict"], evaluate_case("@" + name)["verdict"])

    def test_no_evidence_read_without_approval(self):
        raw = packaged("clean.json")
        def never(_):
            raise AssertionError("Opened a file without an approved case digest")
        for pin in (None, "0" * 64):
            out = review(raw, pin, never, sensitivity=True)
            self.assertEqual(out["verdict"], "HOLD")
            self.assertNotIn("sensitivity", out)
        with self.assertRaisesRegex(ValueError, "complete review"):
            evaluate_case("@clean", intake_only=True, sensitivity=True)

    def test_omission_and_corruption_are_different(self):
        case = example("conflict")
        raw = dump(case).encode()
        out = review(raw, digest(raw), lambda p: b"changed" if p == "depot.csv" else packaged(p),
                     sensitivity=True)
        self.assertEqual(out["verdict"], "HOLD")
        self.assertEqual(out["damaged"], ["depot"])
        self.assertNotIn("depot", [s["source"] for s in out["sensitivity"]["rows"]])

    def test_required_source_can_change_just_a_procedure(self):
        case = example("procedure")
        second = case["sources"]["depot"]
        data = packaged("certified.csv")
        second.update(file="new.csv", sha256=digest(data), coverage=deepcopy(case["sources"]["carrier"]["coverage"]))
        raw = dump(case).encode()
        out = review(raw, digest(raw), lambda p: data if p == "new.csv" else packaged(p),
                     sensitivity=True)
        self.assertEqual((out["finding"], out["procedures"]), ("PASS", "DONE"))
        detail = next(s for s in out["sensitivity"]["rows"] if s["source"] == "depot")
        self.assertEqual((detail["finding"], detail["procedures"]), ("PASS", "OPEN"))
        self.assertTrue(detail["work_changes"])
        self.assertFalse(detail["finding_changes"])
        self.assertEqual(detail["requested"][0]["id"], "U1")

    def test_child_loss_does_not_hide_parent(self):
        out = evaluate_case("@two", sensitivity=True)
        loss = {r["source"]: r for r in out["sensitivity"]["rows"]}
        self.assertEqual(loss["carrier"]["withheld"], ["carrier", "replica"])
        self.assertEqual(loss["replica"]["withheld"], ["replica"])
        self.assertEqual(out["verdict"], "HOLD")
