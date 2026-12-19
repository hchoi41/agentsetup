"""Use real package data and local passage files. Never turn a quote into a decision."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from .compute import digest
from .passages import inspect, locate, requirements
from .claims import plan
from .io import raw_resource, resource, parse, dump
from .linked_tests import cli


class PassageTests(TestCase):
    def setUp(self):
        self.packet = parse(resource("close-passages.json"))
        self.design = parse(resource("close-plan.json"))
        self.plan = plan(self.design)
        self.opened = []

    def check(self, pin=None, budget=None):
        raw = dump(self.packet).encode()
        self.opened.clear()

        def read(name):
            self.opened.append(name)
            return raw_resource(name)
        return locate(self.plan, raw, read, pin=pin or digest(raw), budget=budget)

    def test_example_and_input_order(self):
        status, data = cli("decompose", "@close", "--budget", "2", "--passages", "@close")
        p = parse(data)
        self.assertEqual(status, 0)
        self.assertEqual(p["passages"]["status"], "LOCATED")
        self.assertEqual(len(p["passages"]["locations"]), 14)
        self.assertNotIn("verdict", p)
        self.assertNotIn("verdict", p["passages"])
        self.assertEqual(self.check()["status"], "LOCATED")

    def test_cap_and_digest_apply_before_source_reads(self):
        self.assertEqual(self.check(budget=1)["status"], "REVIEW")
        self.assertEqual(self.opened, [])
        self.assertEqual(self.check(pin="0" * 64)["attempted"], [])
        self.packet["plan_sha256"] = "f" * 64
        self.assertEqual(self.check()["attempted"], [])

    def test_an_id_is_not_a_condition(self):
        self.packet["citations"] = [c for c in self.packet["citations"] if c["target"] != "claim:value"]
        self.assertEqual(self.check()["missing"], {"claim:value": [["activity"]]})

    def test_changed_file_and_other_copy(self):
        self.packet["sources"]["activity"]["sha256"] = "c" * 64
        out = self.check()
        self.assertEqual(out["status"], "REVIEW")
        self.assertEqual(out["records"]["activity"]["issue"], "File changed")
        self.assertTrue(all(x["source"] != "activity" for x in out["locations"]))

    def test_separate_request(self):
        item = {"id": "U", "text": "Inspect the carrier statement", "evidence": [["activity"]]}
        self.plan = plan(self.design, {}, [item])
        self.assertEqual(self.check()["attempted"], [])
        self.packet["requests_sha256"] = requirements(self.plan)[1]
        self.assertIn("request:U", self.check()["missing"])
        self.packet["citations"].append(dict(self.packet["citations"][-1], target="request:U"))
        self.assertEqual(self.check()["status"], "LOCATED")
        item["text"] = "Inspect all records"
        self.assertEqual(self.check()["attempted"], [])

    def test_opposing_excerpt_never_suppressed(self):
        self.packet["citations"].append(dict(self.packet["citations"][0], role="oppose"))
        self.assertIn("Review opposing evidence for claim:authority", self.check()["issues"])
        self.assertEqual(self.check()["status"], "REVIEW")

    def test_wrong_line_or_changed_spacing(self):
        q = self.packet["citations"][0]
        q["line"] = 2
        self.assertEqual(self.check()["status"], "REVIEW")
        q.pop("line")
        q["quote"] = q["quote"].replace(" ", "  ", 1)
        self.assertEqual(self.check()["status"], "REVIEW")

    def test_bad_locators(self):
        q = self.packet["citations"][0]
        for line in (False, 0, 1.5, -1, [], "3"):
            q["line"] = line
            with self.assertRaises(ValueError):
                self.check()
            self.assertEqual(self.opened, [])
        q["line"] = 3
        q["source"] = "activity"
        with self.assertRaises(ValueError):
            self.check()
        self.assertEqual(self.opened, [])

    def test_local_list_with_local_evidence(self):
        with TemporaryDirectory() as tmp:
            envelope = Path(tmp) / "evidence.json"
            raw = raw_resource("close-passages.json")
            envelope.write_bytes(raw)
            for row in self.packet["sources"].values():
                (Path(tmp) / row["file"]).write_bytes(raw_resource(row["file"]))
            self.assertEqual(inspect(self.plan, str(envelope), None, 2)["attempted"], [])
            actual = inspect(self.plan, str(envelope), digest(raw), 2)
            self.assertEqual(actual["status"], "LOCATED")
            (Path(tmp) / "close-activity.csv").write_bytes(b"other text")
            self.assertEqual(inspect(self.plan, str(envelope), digest(raw), 2)["status"], "REVIEW")

    def test_incompatible_cli_options(self):
        args = ("decompose", "@close")
        self.assertEqual(cli(*args, "--passages-pin", "1" * 64)[0], 3)
        self.assertEqual(cli(*args, "--passages", "@close", "--opened", "activity")[0], 3)
        self.assertEqual(cli(*args, "--passages", "@close", "--budget", "1")[0], 2)
