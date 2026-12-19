"""Regression controls for the boundaries of a linked review."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from .brief import brief
from .case_cli import evaluate_case
from .docket import design_hash, outline
from .evidence import local_path, packaged
from .linked_tests import cli, example, mutated
from .io import dump
from .compute import digest


def single(name="clean", kind="number"):
    """Keep only the condition we are exercising and the records it needs."""
    case = example(name)
    test = next(c for c in case["checks"] if c["kind"] == kind)
    case["checks"] = [test]
    keep = set(test["inputs"]) | {test.get(k) for k in ("report", "rule", "roster")}
    case["sources"] = {k: v for k, v in case["sources"].items() if k in keep}
    case["claim"] = test["question"]
    return case


def omit(item):
    for k in ("file", "sha256", "coverage"):
        item.pop(k, None)


def procedure(case, source, text):
    check = case["checks"][0]
    case["user"] = [dict(id="U1", criterion=check["criterion"], text=text, maps_to=check["id"], evidence=[[source]])]


def attest(case, a, b):
    case["basis"]["independence"] = [dict(sources=[a, b], reference="Signed observation record B52",
        reason="Separate original measurements at the point of service. No shared recording or extraction.")]


def competing():
    register = example("register")
    gross = deepcopy(register["rules"][0])
    gross.update(id="G4", reference="Additional clause G4", definition="Gross billings before returns at two percent",
                 context_only={"returns": "Gross billing excludes the returns used by the other provision."},
                 formula={"op": "multiply", "args": ["sales", "factor"]})
    register["rules"].append(gross)
    return register


def compare_scenario(name):
    case = single(kind="every")
    frozen = outline(case)["design_sha256"]
    first = deepcopy(case["checks"])
    if name == "overwritten":
        first[0]["challenge"] += " Also consider whether the flag was entered twice."
        case["checks"] = deepcopy(first)
    case.update(mode="compare", prior=dict(record="Separate log held before disclosure",
                                           design_sha256=design_hash(case, first), checks=first))
    procedure(case, "carrier", "Test the courier log against the delivery clause.")
    case["user"][0].update(relation="equivalent")
    return case, None if name == "unanchored" else frozen


def scenario(name):
    data = {}
    if name == "only_number":
        return evaluate_case("@narrow")
    if name in ("distinct", "retyped", "lineage"):
        case = single("two", "every")
        other = case["sources"]["replica"]
        if name != "lineage":
            del other["parents"]
            other.update(standing="primary", origin="Depot gate clock", locator="Gate sensor log")
        if name != "retyped":
            attest(case, "carrier", "replica")
        data["copy_a.csv"] = packaged("certified.csv")
    elif name in ("compare", "overwritten", "unanchored"):
        case, anchor = compare_scenario(name)
        return mutated(case, prior_pin=anchor)
    elif name in ("inactive_purpose", "quarter", "stale_scope"):
        case = single()
        if name == "inactive_purpose":
            case["purpose"] = "Board review"
            for row in case["sources"].values():
                row["coverage"]["purpose"] = case["purpose"]
            rules = example("register")
            rules["rules"][0]["purposes"] = ["Pilot only"]
            data["register.json"] = dump(rules).encode()
        elif name == "quarter":
            case["sources"]["sales"]["coverage"].update(period_from="2026-01-01", as_of="2026-03-31")
        else:
            case["sources"]["sales"]["coverage"]["population"] = "All geographic regions"
    elif name in ("conditional", "numerical"):
        case = single()
        procedure(case, "sales", "Apply both net and gross provisions to the ledger.")
        data["register.json"] = dump(competing()).encode()
        if name == "numerical":
            omit(case["sources"]["sales"])
    elif name in ("every", "timeout"):
        case = single("policies", "every")
        if name == "timeout":
            omit(case["sources"]["carrier"])
        else:
            procedure(case, "carrier", "Test arrival against both delivery clauses.")
    elif name in ("same_denial", "single_negative"):
        case = single()
        second = dict(case["sources"]["sales"], file="second.csv", origin="Independent settlement clearing",
                      locator="Separate measurement statement")
        case["sources"]["other"] = second
        case["checks"][0].update(inputs=["sales", "other"], confirmations=2)
        data["claim.csv"] = packaged("claim.csv").replace(b"2000.00", b"2000.01")
        if name == "same_denial":
            attest(case, "sales", "other")
            data["second.csv"] = packaged("ledger.csv")
        else:
            omit(second)
    elif name in ("unknown_cost", "transformed"):
        case = single("procedure", "every")
        case.update(mode="delegate")
        if name == "unknown_cost":
            del case["user"]
            for k in ("carrier", "depot"):
                omit(case["sources"][k])
                case["sources"][k]["cost"] = None
            case["estimates"] = [{"sources": ["carrier", "depot"], "minutes": 15}]
        else:
            case["user"][0].pop("relation", None)
    elif name == "paid_price":
        case = single(kind="every")
        case["sources"]["carrier"]["cost"] = None
    elif name == "unreviewed":
        case = single("late", "every")
        case["basis"]["confirmed"] = False
    else:
        raise ValueError("Unknown exercise")
    return mutated(case, data)


class ScopeTests(TestCase):
    def test_recorded_scope_precedes_matching_bytes(self):
        for name in ("quarter", "stale_scope", "inactive_purpose"):
            r = scenario(name)
            self.assertEqual(r["verdict"], "HOLD")
            self.assertFalse(r["executed"])
            if name == "inactive_purpose":
                self.assertIn("purpose", r["checks"][0]["screening"][0]["finding"])
            else:
                self.assertTrue(next(x["coverage_gaps"] for x in r["sources"] if x["id"] == "sales"))
        c = single()
        del c["sources"]["terms"]["coverage"]
        self.assertEqual(mutated(c)["verdict"], "HOLD")

    def test_independence_uses_lineage_and_confirmed_origin(self):
        self.assertEqual(scenario("distinct")["verdict"], "PASS")
        self.assertIn("Signed observation record B52", brief(scenario("distinct")))
        self.assertEqual(scenario("retyped")["independence_questions"], [["carrier", "replica"]])
        self.assertEqual(scenario("lineage")["verdict"], "HOLD")
        self.assertEqual(scenario("same_denial")["finding"], "FAIL")
        self.assertEqual(scenario("single_negative")["finding"], "HOLD")

    def test_previous_plan_is_a_separate_input(self):
        for variant, state in (("compare", "MATCH"), ("overwritten", "CHANGED"), ("unanchored", "MISSING")):
            r = scenario(variant)
            self.assertEqual(r["prior_anchor"], state)
            self.assertEqual(r["verdict"], "PASS" if state == "MATCH" else "HOLD")
            self.assertEqual(r["finding"], "PASS")
            self.assertIn(r["prior"]["design_sha256"], brief(r))
        case, anchor = compare_scenario("compare")
        for item, name in ((case["checks"][0], "criterion"), (case["sources"]["carrier"], "origin")):
            original = item[name]
            item[name] += " Changed"
            case["prior"]["checks"] = deepcopy(case["checks"])
            case["prior"]["design_sha256"] = design_hash(case, case["checks"])
            self.assertEqual(mutated(case, prior_pin=anchor)["prior_anchor"], "CHANGED")
            item[name] = original

    def test_cli_uses_a_separate_pre_disclosure_design_pin(self):
        case, anchor = compare_scenario("compare")
        with TemporaryDirectory() as d:
            p = Path(d) / "case.json"
            p.write_bytes(dump(case).encode())
            for row in case["sources"].values():
                (p.parent / row["file"]).write_bytes(packaged(row["file"]))
            args = ("review", str(p), "--pin", digest(p.read_bytes()))
            self.assertEqual(cli(*args, "--prior-pin", anchor)[0], 0)
            self.assertEqual(cli(*args)[0], 2)
            self.assertEqual(cli(*args, "--prior-pin", "9" * 64)[0], 2)
            self.assertEqual(cli("review", str(p), "--plan", "--prior-pin", anchor)[0], 3)
            self.assertEqual(cli("review", str(p), "--intake", "--prior-pin", anchor)[0], 3)

    def test_user_procedure_in_delegated_review(self):
        r = scenario("transformed")
        self.assertEqual((r["mode"], r["finding"], r["procedures"], r["verdict"]),
                         ("delegate", "PASS", "OPEN", "HOLD"))
        self.assertNotIn("comparison", brief(r))
        self.assertNotIn("user list", brief(r))
        self.assertIn("requested work open on U1", r["headline"])
        r = scenario("unreviewed")
        self.assertEqual((r["finding"], r["verdict"]), ("FAIL", "HOLD"))
        self.assertIn("FAIL conditional", r["headline"])

    def test_conditionals_completed_despite_contested_authority(self):
        for name in ("conditional", "every"):
            r = scenario(name)
            self.assertEqual((r["verdict"], r["procedures"], r["user_finding"]), ("CONFLICT", "DONE", "CONFLICT"))
            self.assertEqual({t["finding"] for t in r["user_checks"][0]["conditional_tests"]}, {"PASS", "FAIL"})
            self.assertTrue(r["executed"])
            self.assertTrue(r["checks"][0]["routes"][0]["conditional_execution"])

    def test_conflicting_terms_do_not_disappear_without_observations(self):
        for name, procedure_state in (("timeout", "NONE"), ("numerical", "OPEN")):
            r = scenario(name)
            self.assertEqual((r["verdict"], r["procedures"]), ("CONFLICT", procedure_state))
            key = r["checks"][0]["routes"][0]["unavailable"][0]
            self.assertIn(key, r["checks"][0]["reason"])
            self.assertIn(key, r["retrieval"]["sources"])
            self.assertFalse(r["executed"])

    def test_unpriced_bundles_preserve_options(self):
        r = scenario("unknown_cost")["retrieval"]
        self.assertEqual(r["unknown_costs"], ["carrier", "depot"])
        self.assertEqual(len(r["combinations"]), 2)
        self.assertEqual(r["estimates"][0]["minutes"], 15)
        self.assertFalse(r["sources"])
        self.assertIsNone(r["total"])
        self.assertEqual(scenario("paid_price")["verdict"], "PASS")

    def test_context_fields_cannot_remove_required_operands_or_constants(self):
        for context in ({"sales": "Ignore the amount"}, {"factor": "Ignore the rate"},
                        {"new": "Phantom row"}, {"returns": "?"}, {"returns": ""}):
            c = single()
            reg = competing()
            rule = reg["rules"][-1]
            rule["context_only"] = context
            self.assertEqual(mutated(c, {"register.json": dump({"rules": [rule]}).encode()})["verdict"], "HOLD")
        reg = example("register")
        reg["rules"][1]["context_only"] = {"value": "Ignore actual arrival"}
        self.assertEqual(mutated(single(kind="every"), {"register.json": dump(reg).encode()})["verdict"], "HOLD")

    def test_reject_incomplete_competitor_even_if_ledger_unavailable(self):
        for field_name in ("formula", "test", "exclude", "units", "exceptions"):
            c = single()
            omit(c["sources"]["sales"])
            reg = competing()
            del reg["rules"][-1][field_name]
            r = mutated(c, {"register.json": dump(reg).encode()})
            self.assertEqual(r["verdict"], "HOLD")
            self.assertTrue(r["checks"][0]["incomplete_provisions"])

    def test_local_path_boundary(self):
        for path in ("//example/share/record.json", r"\\example\share\record.json", r"\\?\C:\x\record.json"):
            with self.assertRaises(ValueError):
                local_path(path)
        import os, stat
        from types import SimpleNamespace
        with TemporaryDirectory() as d:
            parent = Path(d)
            source = parent / "review.json"
            actual = Path.lstat
            def fake_link(path):
                if path == parent:
                    return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
                return actual(path)
            with patch.object(Path, "lstat", fake_link):
                with self.assertRaisesRegex(ValueError, "linked parents"):
                    local_path(source)
            if os.name == "nt":
                with patch("ctypes.windll.kernel32.GetDriveTypeW", return_value=4):
                    with self.assertRaisesRegex(ValueError, "drive"):
                        local_path(source)
