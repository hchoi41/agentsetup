"""Validate operator reports including values actually saved and executable formula boundaries."""
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .case_cli import PINS, evaluate_case, write_case
from .inspection import packet, build, MAX_ROWS
from .io import dump
from .receipt import inspect
from .workbook_check import NS


def record(out):
    return (dump(out, pretty=True) + "\n").encode("utf8")


class InspectionViews(TestCase):
    def test_all_decisions_have_the_right_view(self):
        for n in PINS:
            o = evaluate_case(n)
            p = packet(o, record(o))
            self.assertEqual(p["sheets"][0]["rows"][0][-1], o["verdict"])
            self.assertEqual([r[1] for r in p["checks"]], [x["verdict"] for x in o["checks"]])
            self.assertEqual(bool(o["user_checks"]), "Requests" in [s["name"] for s in p["sheets"]])
            if n in ("@conflict", "@partial", "@procedure", "@copies", "@policies"):
                self.assertIsNone(p["trial"])

    def test_unresolved_provisions_keep_their_results(self):
        from .brief import brief
        from .priority_tests import priority
        from .trace_tables import tables
        for name, statuses, amount, count in (
                ("same_terms", ["PASS", "PASS"], True, 2),
                ("multiple_overlap", ["PASS", "FAIL", "HOLD"], False, 2),
                ("@policies", ["FAIL", "PASS"], False, 8)):
            o = evaluate_case(name) if name[0] == "@" else priority(name)
            self.assertIn(o["verdict"], ("HOLD", "CONFLICT"))
            spec = packet(o, record(o))
            by_name = {s["name"]: s["rows"][1:] for s in spec["sheets"]}
            self.assertEqual([r[4] for r in by_name["Candidates"]], statuses)
            self.assertEqual("Same conditional amount" in brief(o), amount)
            table = tables(o)["members.csv" if name[0] == "@" else "predicates.csv"]
            self.assertEqual(len(table.splitlines()) - 1, count)
            self.assertIn(b"candidate_2", table)
            self.assertNotIn(b"candidate_3", table)
        self.assertIn("required <= limit", brief(o))
        self.assertIn("required < limit", brief(o))

    def test_same_sum_counterexample(self):
        o = evaluate_case("@late")
        a = packet(o, record(o))["trial"]
        self.assertEqual(a["swap"], [6, 619, 8, 659])
        original = [x[1] for x in a["rows"]]
        swapped = list(original)
        swapped[0], swapped[2] = swapped[2], swapped[0]
        self.assertEqual(sum(original), sum(swapped))
        self.assertTrue(all(n < r[2] for n, r in zip(swapped, a["rows"])))
        self.assertFalse(all(n < r[2] for n, r in zip(original, a["rows"])))
        x = evaluate_case("@clean")
        self.assertIsNone(packet(x, record(x))["trial"]["swap"])

    def test_excel_never_silently_omits_extra_rows(self):
        o = evaluate_case("@late")
        path = o["checks"][-1]["routes"][0]
        path["rows"] *= MAX_ROWS // len(path["rows"]) + 1
        with self.assertRaisesRegex(ValueError, "2,000"):
            packet(o, record(o))


class InspectionBooks(TestCase):
    def test_literal_claim_and_file_receipt(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder) / "evidence"
            o = evaluate_case("@late")
            o["claim"] = "=1+2"
            o["checks"][0]["question"] = "  =3+4"
            pin = write_case(o, dest, True)
            path = dest / "review.xlsx"
            self.assertIn(path.name, inspect(dest, pin)["checked"])
            with ZipFile(path) as z:
                page = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
                cells = {cell.get("r"):cell for cell in page.iter(NS+"c")}
                self.assertFalse(list(page.iter(NS+"f")))
                self.assertIn("=1+2", cells["B3"].findtext(NS+"v"))
                self.assertIn("=3+4", cells["D9"].findtext(NS+"v"))
                trial = ET.fromstring(z.read("xl/worksheets/sheet2.xml"))
                cells = {cell.get("r"):cell for cell in trial.iter(NS+"c")}
                self.assertEqual(cells["H11"].findtext(NS+"v"), "FAIL")
                self.assertEqual(cells["H18"].findtext(NS+"v"), "Yes")
                self.assertEqual(cells["F18"].findtext(NS+"v"), "2546")
                self.assertTrue(cells["H11"].findtext(NS+"f"))
            path.write_bytes(path.read_bytes()+b"x")
            self.assertEqual(inspect(dest, pin)["changed"], [path.name])

    def test_scope_with_a_missing_procedure(self):
        o = evaluate_case("@procedure")
        with ZipFile(io.BytesIO(build(o, record(o)))) as z:
            names = [x.get("name") for x in ET.fromstring(z.read("xl/workbook.xml")).iter(NS+"sheet")]
            self.assertIn("Requests", names)
            self.assertNotIn("Experiment", names)
            page = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
            cells = {cell.get("r"):cell.findtext(NS+"v") for cell in page.iter(NS+"c")}
            self.assertEqual([cells[k] for k in ["C6","D6","F6"]], ["PASS","OPEN","HOLD"])
