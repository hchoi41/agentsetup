"""End-to-end checks from a case specification to an inspectable decision."""
import csv
import io
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .case_cli import PINS, evaluate_case, write_case
from .cli import main
from .compute import digest
from .coverage import coverage
from .docket import outline
from .evidence import basename, packaged
from .io import dump, parse
from .review_case import conjunction, review
from .trace_tables import tables


def example(name="clean"):
    return parse(packaged(name + ".json").decode("utf-8"))


def mutated(obj, new_data=None, unpinned=None, prior_pin=None):
    """Re-pin intentionally changed fixtures unless the test changes a file after review."""
    new_data = new_data or {}
    unpinned = unpinned or {}
    case = deepcopy(obj)
    for row in case["sources"].values():
        if row.get("file") in new_data:
            row["sha256"] = digest(new_data[row["file"]])
    raw = dump(case).encode()
    def read(name):
        if name in unpinned:
            return unpinned[name]
        if name in new_data:
            return new_data[name]
        return packaged(name)
    return review(raw, digest(raw), read, prior_pin)


def cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = main(list(args))
    return status, (err if status == 3 else out).getvalue()


class ReviewWorkflow(TestCase):
    def test_reference_cases(self):
        groups = {"PASS": "alternative clean compared limit narrow", "FAIL": "counter late report",
                  "CONFLICT": "conflict policies", "HOLD": "cause copies partial procedure recovery two"}
        self.assertEqual(set(PINS), {"@" + x for names in groups.values() for x in names.split()})
        for state, names in groups.items():
            for name in names.split():
                with self.subTest(case=name):
                    got = evaluate_case("@" + name)
                    self.assertEqual(got["verdict"], state)
                    self.assertEqual(got["case_sha256"], PINS["@" + name])
                    self.assertTrue(got["next"])
                    self.assertTrue(got["illustration"])

    def test_precedence_between_conditions(self):
        priority = ("FAIL", "CONFLICT", "HOLD", "PASS")
        for n in (1, 2, 3, 4):
            for states in product(priority, repeat=n):
                self.assertEqual(conjunction(states), min(states, key=priority.index))
        with self.assertRaises(ValueError):
            conjunction([])

    def test_only_and_excluded_work(self):
        p = example("narrow")
        got = mutated(p)
        self.assertEqual(got["boundary"], "Requested checks only")
        self.assertEqual(got["procedures"], "DONE")
        self.assertTrue(got["outside"])
        self.assertEqual(len(got["checks"]), 1)
        p["user"][0]["criterion"] = "Just round it"
        with self.assertRaisesRegex(ValueError, "criterion"):
            mutated(p)
        p = example("clean")
        p.update(mode="only", user=example("narrow")["user"])
        with self.assertRaisesRegex(ValueError, "Only run"):
            mutated(p)
        p = example("narrow")
        p["sources"]["other"] = dict(p["sources"]["sales"], file="second.csv")
        p["checks"][0]["inputs"].append("other")
        with self.assertRaisesRegex(ValueError, "Only run"):
            mutated(p)

    def test_requested_activity_survives_alternative_proof(self):
        got = evaluate_case("@procedure")
        self.assertEqual((got["finding"], got["user_finding"], got["procedures"], got["verdict"]),
                         ("PASS", "HOLD", "OPEN", "HOLD"))
        self.assertEqual(got["retrieval"]["sources"], ["depot"])
        self.assertEqual(got['mode'], 'delegate')
        self.assertEqual(got['comparison'], 'None')
        planned = example('procedure')
        planned['mode'] = 'compare'
        planned['user'][0]['relation'] = 'alternative'
        self.assertIn('Informed', mutated(planned)['comparison'])
        self.assertFalse(evaluate_case("@alternative")["retrieval"]["sources"])
        p = example("procedure")
        p["sources"]["depot"].update(file="depot.csv", sha256=digest(packaged("depot.csv")))
        self.assertEqual(mutated(p)["verdict"], "HOLD")
        p["sources"]["depot"]["coverage"] = deepcopy(p["sources"]["carrier"]["coverage"])
        got = mutated(p)
        self.assertEqual((got["procedures"], got["finding"]), ("DONE", "CONFLICT"))
        self.assertEqual(got["user_checks"][0]["performed_on"], ["depot"])

    def test_separate_original_and_new_checks(self):
        first = example()
        frozen = outline(first)
        p = example("compared")
        self.assertEqual(frozen["design_sha256"], p["prior"]["design_sha256"])
        self.assertNotIn("verdict", frozen)
        made = mutated(p)
        self.assertNotIn("independent", made)
        self.assertEqual(made["prior"], p["prior"])
        p["checks"][0]["question"] = "Different wording"
        with self.assertRaisesRegex(ValueError, "Preserve the frozen"):
            mutated(p)
        p = example("compared")
        p["prior"]["design_sha256"] = "c" * 64
        with self.assertRaisesRegex(ValueError, "changed"):
            mutated(p)
        p = example("compared")
        p["checks"].append(example("cause")["checks"][-1])
        p["sources"]["memo"] = example("cause")["sources"]["memo"]
        got = mutated(p)
        self.assertEqual((got["user_finding"], got["finding"]), ("PASS", "HOLD"))
        self.assertIn("cause", got["headline"])
        self.assertIn("user list PASS", got["headline"])

    def test_keep_user_wording_threshold_and_uncertainty(self):
        for change in ({"relation": "incompatible"}, {"criterion": "Accept a rounded whole"},
                       {"relation": "unmapped", "maps_to": None}, {"evidence": None}):
            p = example("compared")
            u = p["user"][0]
            u["text"] = "  원본 문구 유지 · 표기 확인  "
            u.update(change)
            for k in list(u):
                if u[k] is None:
                    del u[k]
            got = mutated(p)
            self.assertEqual(got["user_checks"][0]["user"], u)
            self.assertEqual((got["procedures"], got["verdict"]), ("OPEN", "HOLD"))

    def test_scope_confirmation_separate(self):
        for patch in ({"confirmed": False}, {"origin": "ILLUSTRATIVE  PARTNER REPORTING NOTE"}):
            p = example()
            p["basis"].update(patch)
            r = mutated(p)
            self.assertEqual((r["conditional_checks"], r["finding"], r["verdict"]), ("PASS", "PASS", "HOLD"))
            self.assertFalse(r["basis_confirmed"])

    def test_prerequisites_gate_execution(self):
        p = example("report")
        p["checks"][1]["after"] = ["amount"]
        result = mutated(p)
        self.assertEqual(result["verdict"], "FAIL")
        self.assertEqual(result["checks"][1]["blocked_by"], ["amount"])
        self.assertFalse(result["checks"][1]["routes"][0]["execution"])
        p["checks"][0]["after"] = ["service"]
        with self.assertRaisesRegex(ValueError, "Circular"):
            mutated(p)

    def test_scope_and_rule_precede_amount(self):
        p = example()
        p["scope"] = "Board report"
        self.assertFalse(mutated(p)["executed"])
        p = example()
        p["period_from"] = "2025-12-31"
        self.assertEqual(mutated(p)["finding"], "HOLD")
        p = example("policies")
        for values in (packaged("certified.csv"), packaged("switched.csv")):
            r = mutated(p, {"on_limit.csv": values})
            self.assertEqual(r["finding"], "CONFLICT")
            self.assertEqual([x["id"] for x in r["checks"][1]["provisions"]], ["S3", "S4"])

    def test_disagreeing_measurements(self):
        p = example()
        p["sources"]["other"] = dict(p["sources"]["sales"], origin="Other ledger", file="other.csv")
        p["checks"][0]["inputs"].append("other")
        alt = packaged("ledger.csv").replace(b"120000", b"122000")
        r = mutated(p, {"other.csv": alt})
        self.assertEqual(r["verdict"], "CONFLICT")
        self.assertEqual([x["exact"] for x in r["checks"][0]["routes"]], ["2000", "2040"])

    def test_published_unit_and_amount(self):
        p = example()
        for change in (b"id,amount,unit\nNet rebate,2000,KRW\n", b"id,amount,unit\nOTHER,2000,USD\n",
                       b"id,amount,unit\nNet rebate,=2000,USD\n"):
            self.assertEqual(mutated(p, {"claim.csv": change})["finding"], "HOLD")
        r = evaluate_case("@report")
        self.assertEqual(r["checks"][0]["routes"][0]["result"]["reported_minus_display"], "400")

    def test_cost_accounting(self):
        r = evaluate_case("@recovery")["retrieval"]
        self.assertEqual((r["total"], r["sources"], r["optimal"]), (4, ["close"], True))
        shared = {"A": [["k"], ["l"]], "B": [["m"], ["l"]], "U": []}
        for states in [4096, 1]:
            result = coverage(shared, {"k": 3, "m": 3, "l": 4}, max_states=states)
            self.assertEqual(result["optimal"], states > 1)
            self.assertEqual(result["unpriced_questions"], ["U"])
            self.assertTrue(all(any(set(x) <= set(result["sources"]) for x in shared[i]) for i in ("A", "B")))
        with self.assertRaises(ValueError):
            coverage({"A": [["x"]]}, {"x": -3})


class Snapshots(TestCase):
    def test_missing_or_wrong_approval_opens_no_evidence(self):
        raw = packaged("clean.json")
        for pin in (None, "a"*64):
            self.assertEqual(review(raw, pin, lambda _: self.fail())["verdict"], "HOLD")
        with self.assertRaisesRegex(ValueError, "64-character"):
            review(raw, "g"*64, lambda _: self.fail())
        self.assertEqual(review(raw, digest(raw).upper(), packaged)["verdict"], "PASS")

    def test_post_review_changes(self):
        for name in ("register.json", "ledger.csv", "claim.csv", "roster.csv", "certified.csv"):
            with self.subTest(name=name):
                got = mutated(example(), unpinned={name: packaged(name) + b" "})
                self.assertEqual(got["verdict"], "HOLD")
                self.assertEqual(len(got["damaged"]), 1)

    def test_copy_lineage_and_hashes(self):
        p = example("two")
        p["sources"]["replica"].pop("parents")
        p["sources"]["replica"]["standing"] = "primary"
        # A second path to the same bytes is still only one snapshot.
        self.assertEqual(mutated(p)["verdict"], "HOLD")
        alt = packaged("copy_a.csv").replace(b"\n", b"\r\n")
        self.assertEqual(mutated(p, {"copy_a.csv": alt})["verdict"], "HOLD")
        alt = alt.replace(b",619,", b",618,")
        self.assertEqual(mutated(p, {"copy_a.csv": alt})["verdict"], "PASS")
        p["sources"]["replica"]["origin"] = p["sources"]["carrier"]["origin"]
        self.assertEqual(mutated(p, {"copy_a.csv": alt})["verdict"], "HOLD")
        p = example("copies")
        p["sources"]["source"].update(standing="copy", parents=["copy_a"])
        with self.assertRaisesRegex(ValueError, "Circular"):
            mutated(p)
        p = example()
        p["sources"]["sales"].update(standing="copy", parents=["published"])
        self.assertEqual(mutated(p)["verdict"], "HOLD")

    def test_unsafe_or_mislabelled_file(self):
        for bad in ["", ".", "../record.csv", "a/b.csv", "a\\b.txt", "Z:book.csv", "NUL.json", "COM2.csv",
                    "//example/share.csv", "test.xlsx", "a\nb.csv", "Ｕ.csv"]:
            with self.subTest(path=bad), self.assertRaises(ValueError):
                basename(bad)
        self.assertEqual(basename("2026년 검증 자료.csv"), "2026년 검증 자료.csv")
        p = example()
        p["sources"]["sales"]["kind"] = "note"
        with self.assertRaisesRegex(ValueError, "ledger"):
            mutated(p)

    def test_safe_csv_and_iterable_outputs(self):
        got = evaluate_case("@clean")
        got["checks"][1]["routes"][0]["rows"][0]["key"] = ["=1+1"]
        data = tables(got)
        self.assertIn(b"Member =1+1", data["members.csv"])
        with TemporaryDirectory() as d:
            dest = Path(d)/"검증"
            write_case(got, dest)
            self.assertEqual(parse((dest/"decision.json").read_text(encoding="utf8")), got)
            with self.assertRaises(ValueError):
                write_case(got, dest)

    def test_cli_contract(self):
        for cmd, status in (("@clean", 0), ("@late", 1), ("@policies", 2), ("@procedure", 2),
                            ("@copies", 2), ("@recovery", 2), ("@missing", 3)):
            rc, data = cli("review",cmd,"--json")
            self.assertEqual(rc, status)
            self.assertIn("verdict", parse(data))
        self.assertEqual(cli("review", "@clean", "--pin", "f"*64)[0], 3)
        self.assertEqual(cli("review", "@clean", "--xlsx")[0], 3)
        self.assertNotIn("verdict", parse(cli("review","@clean","--plan")[1]))
        self.assertIn("D-A / 47 / r3", cli("review", "@late")[1])

    def test_external_paths_and_changes(self):
        with TemporaryDirectory() as d:
            p = Path(d)/"case.json"
            raw = packaged("clean.json")
            p.write_bytes(raw)
            for entry in example()["sources"].values():
                (p.parent/entry["file"]).write_bytes(packaged(entry["file"]))
            pin = digest(raw)
            args = ("review", str(p), "--json")
            self.assertEqual(cli(*args)[0], 2)
            self.assertEqual(cli(*args, "--pin", pin)[0], 0)
            (p.parent/"ledger.csv").write_bytes(b"")
            self.assertEqual(cli(*args, "--pin", pin)[0], 2)
            directory = p.parent/"not-opened"
            self.assertEqual(cli(*args, "--out", str(directory))[0], 2)
            self.assertFalse(directory.exists())
