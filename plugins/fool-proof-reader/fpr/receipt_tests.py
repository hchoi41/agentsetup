"""The delivery itself is verified separately from the conclusion."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from .case_cli import evaluate_case, write_case
from .compute import digest
from .evidence import packaged
from .io import parse, dump
from .linked_tests import cli
from .receipt import MEMBERS, RECEIPT, inspect


class AuditReceipt(TestCase):
    def test_proposal_only(self):
        with TemporaryDirectory() as folder:
            p = Path(folder) / "case.json"
            p.write_bytes(packaged("compared.json"))
            with patch("fpr.case_cli.review", side_effect=AssertionError("Must not run")):
                status, answer = cli("review", str(p), "--intake", "--json")
                self.assertEqual(status, 0)
                v = parse(answer)
                self.assertEqual(v["candidate_sha256"], digest(p.read_bytes()))
                self.assertEqual(v["requests"][0]["id"], "U1")
                self.assertNotIn("verdict", v)
                self.assertIn("Confirm together", cli("review", str(p), "--intake")[1])
                for opt in (["--plan"], ["--out", str(Path(folder) / "ignored")], ["--pin", "a"*64]):
                    self.assertEqual(cli("review", str(p), "--intake", *opt)[0], 3)

    def test_unchanged_negative_report_is_intact(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "packet"
            rc, data = cli("review", "@late", "--out", str(root), "--json")
            self.assertEqual(rc, 1)
            value = parse(data)
            self.assertEqual(value["verdict"], "FAIL")
            pin = value["export_receipt_sha256"]
            self.assertEqual(pin, digest((root / RECEIPT).read_bytes()))
            self.assertEqual(cli("check-export", str(root))[0], 2)
            good = inspect(root, pin.upper())
            self.assertEqual(good["integrity"], "INTACT")
            self.assertEqual(set(good["checked"]), MEMBERS)
            self.assertNotIn("verdict", good)

    def test_detect_each_changed_or_unavailable_member(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "packet"
            pin = write_case(evaluate_case("@late"), root)
            for name in sorted(MEMBERS):
                p = root / name
                body = p.read_bytes()
                p.write_bytes(body + b" ")
                answer = inspect(root, pin)
                self.assertEqual((answer["integrity"], answer["changed"]), ("DIFFERENT", [name]))
                p.write_bytes(body)
            p = root / "members.csv"
            p.rename(root / "other.csv")
            self.assertEqual(inspect(root, pin)["unavailable"], ["members.csv"])
            self.assertEqual(cli("check-export", str(root), "--pin", pin)[0], 1)

    def test_replaced_receipt_never_selects_new_filenames(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "packet"
            pin = write_case(evaluate_case("@late"), root)
            p = root / RECEIPT
            obj = parse(p.read_text(encoding="utf8"))
            obj["files"]["../other.csv"] = obj["files"].pop("members.csv")
            p.write_bytes(dump(obj).encode())
            with patch("fpr.receipt._hash", side_effect=AssertionError("Must not open")):
                self.assertEqual(inspect(root, pin)["integrity"], "RECEIPT CHANGED")
                self.assertEqual(inspect(root, None)["integrity"], "UNCONFIRMED")
                with self.assertRaises(ValueError):
                    inspect(root, digest(p.read_bytes()))
