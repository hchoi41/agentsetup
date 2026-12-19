"""Acceptance tests for AB-compare-tester. ExcelRoundTrip needs the Codex runtime."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .io import parse, resource
from .ab import export, prepare, HEADER, INDEX_HEADER, _x


class Comparison(TestCase):
    def setUp(self):
        self.data = parse(resource("age-frame.json"))
        self.row = self.data["metrics"][0]

    def test_factual_limits(self):
        a, b, c = self.data["metrics"]
        self.assertEqual((self.data["a"], self.data["b"]), ("홍익", "영희"))
        self.assertEqual((a["a"], a["b"]), ("> 30", "> 30"))
        self.assertIn("≤ 30", a["definition"])
        self.assertTrue(all(m[k] is None for m in (b, c) for k in ("a", "b")))
        self.assertEqual(prepare(self.data)["count"], 3)

    def test_group_depth_excludes_metric(self):
        for n in range(1, 6):
            self.row["groups"] = list("abcde")[:n]
            rows = prepare(self.data)["rows"]
            self.assertEqual([x["level"] for x in rows[:n+1]], list(range(n+1)))
            self.assertEqual(rows[n]["item"]["metric"], self.row["metric"])

    def test_missing_or_sixth_level(self):
        for path in ([],list("abcdef"),["A","","B"],["a","A"],[" A"],"cost",["A",None]):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.row["groups"] = path
                prepare(self.data)

    def test_shared_groups_reassembled(self):
        self.data["metrics"].reverse()
        extra = deepcopy(self.row)
        extra.update(id="M04", metric="Other measure", groups=["Other criteria"])
        self.data["metrics"].append(extra)
        before = deepcopy(self.data)
        rows = prepare(self.data)["rows"]
        self.assertEqual(rows[0]["group"], "Other criteria")
        self.assertEqual(rows[0]["end"], HEADER+3)
        self.assertEqual([r["item"]["id"] for r in rows[1:3]], ["AXIS-2","M04"])
        self.assertEqual(self.data, before)

    def test_conflicting_group_spelling(self):
        self.row["groups"][0] = "age"
        with self.assertRaisesRegex(ValueError, "spelling"):
            prepare(self.data)

    def test_duplicate_identity_and_metric(self):
        other = deepcopy(self.row)
        self.data["metrics"].append(other)
        other["id"] = self.row["id"].lower()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            prepare(self.data)
        other["id"] = "two"
        with self.assertRaisesRegex(ValueError, "repeats a metric"):
            prepare(self.data)

    def test_zero_absence_and_unseen_values(self):
        self.row.update(kind="number", a=0, b=None, source_b="B has no age in years")
        result = prepare(self.data)["rows"][2]["item"]
        self.assertEqual((result["a"], result["b"]), (0, "Unknown"))
        self.row.update(a="N/A", b=12, note="No such measure on A")
        result = prepare(self.data)["rows"][2]["item"]
        self.assertEqual((result["a"], result["b"]), ("N/A", 12))

    def test_evidence_and_reason(self):
        for changes in ({"source_b":""},{"source_a":"Unknown"},{"a":"N/A"},{"basis":"Review"}):
            m = {**self.row, **changes}
            m.pop("note", None)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                prepare({**self.data, "metrics":[m]})

    def test_types_and_precision(self):
        for val in ("123", False, 1234567890123456, float("nan"), 1e-310, 1e308):
            with self.subTest(val=val), self.assertRaises(ValueError):
                prepare({**self.data,"metrics":[{**self.row,"kind":"number","a":val,"b":0}]})
        for val in ("", "a\x00b", 123, [], "x"*32768):
            with self.subTest(kind=type(val)), self.assertRaises(ValueError):
                prepare({**self.data,"metrics":[{**self.row, "b":val}]})

    def test_long_integer_and_gap_range(self):
        for kind,a,b in [("number",10**28+1,10**28),("rate",1e306,-1e306),
                         ("number",1e-307,1.01e-307)]:
            with self.subTest(kind=kind,a=a), self.assertRaises(ValueError):
                prepare({**self.data,"metrics":[{**self.row,"kind":kind,"a":a,"b":b}]})

    def test_reject_unrepresentable_gap_early(self):
        for a, b in [(1, 10**16), (0.01, 10**16), (0.1, 123456789012345)]:
            with self.subTest(a=a, b=b), self.assertRaisesRegex(ValueError, "Rescale"):
                prepare({**self.data, "metrics":[{**self.row, "kind":"number", "a":a, "b":b}]})

    def test_packet_shape(self):
        for change in ({"metrics":[]},{"metrics":None},{"a":self.data["b"]},{"extra":"typo"}):
            with self.assertRaises(ValueError):
                prepare({**self.data, **change})
        with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
            parse('{"a":"one","a":"two"}')

    def test_no_overwrite_or_wrong_suffix(self):
        with TemporaryDirectory() as directory, patch("fpr.ab.runtime") as start:
            p = Path(directory) / "old.xlsx"
            p.write_bytes(b"existing")
            for target in (p,p.with_suffix(".csv"),p.parent / "missing" / "new.xlsx"):
                with self.assertRaises(ValueError):
                    export(self.data, target)
            self.assertEqual(p.read_bytes(), b"existing")
            start.assert_not_called()

    def test_order_group_summaries(self):
        spec = prepare(parse(resource("comparison.json")))
        self.assertEqual((spec["count"],spec["depth"]), (41,5))
        for row in spec["rows"]:
            if "group" not in row:
                continue
            nested = spec["rows"][row["r"]-HEADER:row["end"]-HEADER]
            self.assertTrue(nested)
            self.assertTrue(all(x["level"] > row["level"] for x in nested))
            self.assertTrue(any("item" in x for x in nested))
            if row["end"] != HEADER+len(spec["rows"]):
                self.assertLessEqual(spec["rows"][row["end"]-HEADER]["level"], row["level"])


class ExcelRoundTrip(TestCase):
    def _workbook(self, packet):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "check.xlsx"
            result = export(packet, path)
            with ZipFile(path) as z:
                self.assertIsNone(z.testzip())
                self.assertFalse(any("externalLinks" in n or "vbaProject" in n for n in z.namelist()))
                view, index = [ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml")) for i in (1,2)]
                strings = []
                if "xl/sharedStrings.xml" in z.namelist():
                    strings = ["".join(el.itertext()) for el in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        cells = {c.get("r"):c for c in view.iter(_x("c"))}
        self.assertFalse([k for k,c in cells.items() if c.get("t") == "e"])
        self.assertEqual(view.find(".//"+_x("outlinePr")).get("summaryBelow"), "0")
        self.assertEqual(view.find(".//"+_x("pane")).get("topLeftCell"), f"B{HEADER+1}")
        self.assertEqual(index.find(_x("autoFilter")).get("ref"), f"A{INDEX_HEADER}:I{INDEX_HEADER+result['metrics']}")
        self.assertEqual(len(index.find(_x("hyperlinks"))), result["metrics"])
        def read(address):
            c = cells[address]
            value = c.findtext(_x("v"))
            if c.get("t") == "s":
                return strings[int(value)]
            if c.get("t") == "inlineStr":
                return "".join(c.find(_x("is")).itertext())
            return value
        return result, view, cells, read

    def test_balanced_totals_hide_detail(self):
        data = parse(resource("comparison.json"))
        result, sheet, cells, read = self._workbook(data)
        self.assertEqual(result["counts"], {"Same":24,"Different":13,"Unknown":1,"Review":1,"N/A":2})
        self.assertEqual([int(read(x+"6")) for x in "ABCDEFG"], [41,37,24,13,1,1,2])
        levels = {int(row.get("r")):int(row.get("outlineLevel","0")) for row in sheet.iter(_x("row"))}
        observed = {}
        for row in prepare(data)["rows"]:
            n = str(row["r"])
            self.assertEqual(levels[int(n)], row["level"])
            if "item" in row:
                self.assertEqual(read("G"+n),row["item"]["id"])
                self.assertIsNotNone(cells["F"+n].find(_x("f")))
                observed[read("G"+n)] = (read("F"+n), read("E"+n))
        for k, expected in (("B04",20),("D04",-20),("V01",0),("O04",-50)):
            self.assertEqual(float(observed[k][1]), expected)
        for k, status in (("D02","N/A"),("S03","Review"),("S04","Unknown")):
            self.assertEqual(observed[k][0], status)
            self.assertFalse(observed[k][1])

    def test_verifier_rejects_altered_cells_before_write(self):
        from io import BytesIO
        from .ab import augment
        from .workbook_check import verify_export

        data = parse(resource("comparison.json"))
        spec = prepare(data)
        first = next(str(row["r"]) for row in spec["rows"] if row.get("item", {}).get("id") == "B04")

        def mutate(binary, address, part, replacement, sheet=1):
            out = BytesIO()
            with ZipFile(BytesIO(binary)) as src, ZipFile(out, "w") as dst:
                for member in src.infolist():
                    payload = src.read(member)
                    if member.filename == f"xl/worksheets/sheet{sheet}.xml":
                        root = ET.fromstring(payload)
                        c = next((c for c in root.iter(_x("c")) if c.get("r") == address), None)
                        if c is None:
                            row = next((q for q in root.iter(_x("row")) if q.get("r") == address[1:]), None)
                            if row is None:
                                row = ET.SubElement(root.find(_x("sheetData")), _x("row"), {"r":address[1:]})
                            c = ET.SubElement(row, _x("c"), {"r":address})
                        child = c.find(_x(part))
                        if child is None:
                            c.set("t","str")
                            child = ET.SubElement(c, _x(part))
                        self.assertNotEqual(child.text, replacement)
                        child.text = replacement
                        payload = ET.tostring(root, encoding="utf-8")
                    dst.writestr(member, payload)
            return out.getvalue()

        def changed(raw, plan):
            original = augment(raw, plan)
            self.assertEqual(verify_export(original, spec)["verdict"], "PASS")
            for addr, part, replacement, sheet in [
                    ("E"+first, "v", "21", 1), ("E"+first, "f", "20", 1),
                    ("F"+first, "v", "Same", 1), ("F"+first, "f", '"Different"', 1),
                    ("C"+first, "v", "999", 1), ("A6", "v", "42", 1), ("C9", "v", "Metrics   0", 1),
                    ("A7", "v", "wrong ID", 2), ("A9", "v", "L1    Billing", 1),
                    ("F9", "v", "Different", 1), ("G9", "v", "X", 1), ("I10", "v", "Stray", 1),
                    ("D5", "v", "Same", 1), ("D6", "v", "Metric", 2), ("A48", "v", "Extra row", 2)]:
                with self.subTest(cell=addr, part=part), self.assertRaises(ValueError):
                    verify_export(mutate(original, addr, part, replacement, sheet), spec)
            return mutate(original, "E"+first, "v", "21")

        with TemporaryDirectory() as tmp, patch("fpr.ab.augment", changed):
            p = Path(tmp) / "bad.xlsx"
            previews = Path(tmp) / "previews"
            with self.assertRaisesRegex(ValueError, "Stored value"):
                export(data, p, previews)
            self.assertFalse(p.exists())
            self.assertFalse(previews.exists())
            with patch("fpr.ab.augment", augment):
                retry = export(data, p, previews)
            self.assertEqual(retry["python_check"]["verdict"],"PASS")
            self.assertTrue(p.is_file())
            self.assertEqual({f.name for f in previews.iterdir() if f.stat().st_size},
                             {"compare.png", "index.png", "evidence.png", "inspection.txt"})

    def test_text_is_literal_and_missing_is_not_zero(self):
        data = parse(resource("age-frame.json"))
        prototype = data["metrics"][0]
        data["metrics"] += [dict(prototype,id=f"ID-{i}",groups=["Codes"],metric=f"Pair {i}",a=a,b=b)
                            for i,(a,b) in enumerate([("00123","123"),("=1+3","=1+3"),("ABC","abc")])]
        data["metrics"] += [dict(data["metrics"][1], id="Z",groups=["Codes"],metric="Count",a=0,b=None)]
        data["metrics"] += [dict(data["metrics"][1], id=f"Small-{i}",groups=["Precision"],
                                 metric=f"Small gap {i}",a=a,b=b)
                            for i,(a,b) in enumerate([(0,1e-13),(1,1.00000000000001)])]
        result, sheet, cells, read = self._workbook(data)
        self.assertEqual(result["counts"],{"Same":2,"Different":4,"Unknown":3,"Review":0,"N/A":0})
        self.assertEqual(result["python_check"]["precision_guards"], 1)
        self.assertEqual(result["python_check"]["statuses"], len(data["metrics"]))
        self.assertEqual(result["python_check"]["numeric_gaps"], 2)
        self.assertEqual(result["python_check"]["summary_cells"], 7)
        for row in prepare(data)["rows"]:
            if "item" in row:
                n = str(row["r"])
                for k,c in (("a","C"),("b","D")):
                    if type(row["item"][k]) in (int,float):
                        self.assertEqual(float(read(c+n)),row["item"][k])
                    else:
                        self.assertEqual(read(c+n), str(row["item"][k]))
                    self.assertIsNone(cells[c+n].find(_x("f")))
