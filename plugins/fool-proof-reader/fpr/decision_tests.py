"""Regression cases for claim planning and scoped decisions. All records are fictional."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .claims import plan
from .cli import main
from .compute import digest
from .io import dump, parse, raw_resource, resource
from .rules import verify


def check_cli(args, code):
    out = StringIO()
    err = StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        actual = main(args)
    if actual != code:
        raise AssertionError((args, actual, err.getvalue(), out.getvalue()))
    return parse((err if code == 3 else out).getvalue())


class Planning(TestCase):
    def setUp(self):
        self.p = parse(resource("fx-plan.json"))
        self.i = parse(resource("fx-inventory.json"))
        self.u = parse(resource("fx-user.json"))

    def test_minimal_and_alternate_proof(self):
        first = plan(self.p, self.i)
        self.assertNotIn("verdict", first)
        self.assertEqual(first["checks_with_gaps"], ["principal", "fx"])
        steps = {s["check"]["id"]: s for s in first["execution_order"]}
        self.assertEqual(steps["principal"]["missing_any_one_route"],
                         [["collections"], ["reconciled_rollforward"]])
        self.assertEqual(steps["fx"]["blocked_by_prior_gaps"], ["principal"])
        for alias in ("collections", "reconciled_rollforward"):
            result = plan(self.p, {**self.i, alias: "book page 4"})
            self.assertFalse(result["checks_with_gaps"])
            self.assertNotIn("verdict", result)

    def test_alternative_basis_for_holding_a_claim(self):
        # Two distinct grounds for the same missing evidence. No vote on the underlying claim.
        self.p["checks"] = [{"id": "site", "question": "Is a unique count unresolved?",
                             "criterion": "Show ambiguous IDs or an unavailable crosswalk and multiple certificates.",
                             "evidence": [["aliases"], ["crosswalk_gap", "multi"]]}]
        self.assertEqual(plan(self.p, {"multi": "p1"})["checks_with_gaps"], ["site"])
        for i in ({"aliases": "p1"}, {"multi": "p1", "crosswalk_gap": "p3"}):
            self.assertEqual(plan(self.p, i)["checks_with_gaps"], [])

    def test_no_false_independence_or_silent_merging(self):
        self.u[0]["text"] = " 원본 문구 그대로  "
        before = deepcopy(self.u)
        first = plan(self.p)
        c = plan(self.p, self.i, self.u, first["plan_sha256"])
        self.assertTrue(c["pin_checked"])
        pairs = c["comparison"]
        self.assertEqual([x["user"] for x in pairs if "user" in x], before)
        self.assertEqual([x["relation"] for x in pairs],
                         ["mapped", "mapped", "user_only", "agent_only", "agent_only"])
        self.assertEqual((pairs[0]["criterion"], pairs[0]["wording_same"]), ("same", False))
        self.assertEqual((pairs[1]["criterion"], pairs[1]["evidence"]), ("different", "different"))
        self.assertNotIn("independent", c)
        self.p["scope"] += " expanded"
        with self.assertRaises(ValueError):
            plan(self.p, self.i, self.u, first["plan_sha256"])

    def test_bank_request_survives_alternate_balance(self):
        supply = {**self.i, "reconciled_rollforward": "ledger line 9"}
        result = plan(self.p, supply, self.u)
        self.assertEqual(result["checks_with_gaps"], [])
        self.assertEqual(result["user_checks_with_gaps"], ["U2"])
        self.assertEqual(result["user_evidence_unspecified"], ["U3"])
        self.assertEqual(result["comparison"][1]["user_coverage"]["missing_any_one_route"], [["bank_advice"]])
        result = plan(self.p, {**supply, "bank_advice": "bank p2"}, self.u)
        self.assertFalse(result["user_checks_with_gaps"])
        self.assertFalse(result["inventory_not_requested"])
        self.u[2]["evidence"] = [["slide"], ["source", "copy"]]
        self.assertEqual(plan(self.p, self.i, self.u)["user_checks_with_gaps"], ["U2", "U3"])

    def test_reject_null_optional_files(self):
        with TemporaryDirectory() as root:
            p = Path(root)/"empty.json"
            p.write_text("null", encoding="utf8")
            for option in ("--inventory", "--checklist"):
                check_cli(["decompose", "@fx", option, str(p)], 3)

    def test_invalid_plans(self):
        for bad in ({"after": ["fx"]}, {"after": ["absent"]}, {"after": ["x", "x"]},
                    {"id": "fx"}, {"evidence": [[]]}, {"evidence": []},
                    {"evidence": [["a", "b"], ["b", "a"]]}, {"evidence": [["a", "a"]]},
                    {"id": " "}, {"criterion": ""}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                copy = deepcopy(self.p)
                copy["checks"][0].update(bad)
                plan(copy)
        for u in (self.u + self.u, [{"id": "p", "text": "abc", "maps_to": "ghost"}]):
            with self.assertRaises(ValueError):
                plan(self.p, self.i, u)

    def test_cycle_and_reversed_input(self):
        self.p["checks"].reverse()
        ids = [s["check"]["id"] for s in plan(self.p)["execution_order"]]
        self.assertEqual((ids[0], ids[-1]), ("basis", "fx"))
        self.p["checks"][1]["after"] = ["fx"]
        with self.assertRaisesRegex(ValueError, "Circular"):
            plan(self.p)

    def test_cli_plan_only(self):
        first = check_cli(["decompose", "@fx"], 0)
        merged = check_cli(["decompose", "@fx", "--inventory", "@fx", "--checklist", "@fx",
                            "--frozen", first["plan_sha256"]], 0)
        self.assertEqual(len(merged["comparison"]), 5)
        self.assertNotIn("verdict", merged)
        self.assertEqual(check_cli(["decompose", "@fx", "--frozen", "a"*64], 3)["verdict"], "INVALID")


class RuleChecks(TestCase):
    def setUp(self):
        self.reg = parse(resource("registry.json"))
        self.case = parse(resource("lift-case.json"))
        self.data = raw_resource("lift.csv")
        self.rule = self.reg["rules"][1]

    def decide(self, change=None, data=None, **case):
        reg = deepcopy(self.reg)
        reg["rules"][1].update(change or {})
        raw = dump(reg).encode("utf-8")
        if data is None:
            data = self.data
        claim = {**self.case, "source_sha256": digest(data), **case}
        return verify(claim, raw, digest(raw), data)

    def test_demos(self):
        for k, n, code in (("fx", "3600000", 1), ("lift", "-1", 1), ("rebate", "2000", 0)):
            got = check_cli(["verify-rule", "@"+k], code)
            self.assertEqual(got["exact"], n)
            self.assertTrue(got["execution"])
            self.assertEqual(got["verdict"], "FAIL" if code else "PASS")
            self.assertTrue(got["illustration"])
        self.assertEqual(check_cli(["verify-rule", "@fx"], 1)["result"]["reported_minus_display"], "600000")
        check_cli(["verify-rule", "@fx", "--pin", "x"], 3)

    def test_lift_direction_and_exact_boundary(self):
        self.assertEqual(self.decide(asserted=False)["verdict"], "PASS")
        self.assertEqual(self.decide(data=self.data.replace(b",65,", b",70,"))["verdict"], "PASS")
        zero = self.data.replace(b",57,", b",54,")
        self.assertEqual(self.decide(data=zero)["exact"], "0")
        self.assertEqual(self.decide(data=zero)["verdict"], "FAIL")
        self.assertEqual(self.decide({"test": {"op": "ge", "value": "0"}}, zero)["verdict"], "PASS")
        self.assertEqual(self.decide({"test": {"op": "eq", "value": "-1"}})["verdict"], "PASS")

    def test_binding_scope_and_approval(self):
        for changed in ({"scope": "Board only"}, {"status": "draft"}, {"authority": " "},
                        {"status": "withdrawn"}, {"status": "pending"}, {"status": True},
                        {"metric": "Gross lift"}, {"version": ""}, {"from": "2026-05-02"},
                        {"through": "2026-04-30"}, {"through": "2026-02-29"},
                        {"origin": "ANALYST  MEMO"}, {"origin": None}, {"authority": "unknown"}, {"authority": "unverified"},
                        {"origin": "미확인"}, {"reference": "missing"},
                        {"exceptions": ["Check waiver"]}, {"exceptions": None},
                        {"test": {"op": "judgment"}}, {"reference": "?"}):
            with self.subTest(changed=changed):
                result = self.decide(changed)
                self.assertEqual(result["verdict"], "HOLD")
                self.assertFalse(result["execution"])
        self.assertEqual(self.decide({"from": "2026-05-01", "through": "2026-05-01"})["verdict"], "FAIL")

    def test_board_only_is_not_internal_authority(self):
        board = next(r for r in self.reg["rules"] if r["id"] == "B18")
        check = self.decide()
        self.assertEqual(check["verdict"], "FAIL")
        screening = {e["id"]:e["finding"] for e in check["screening"]}
        self.assertEqual(screening["B18"], "Different metric or scope")
        for variant in (board, dict(board, scope="unknown")):
            raw = dump({"rules": [variant]}).encode()
            check = verify(self.case, raw, digest(raw), self.data)
            self.assertEqual(check["verdict"], "HOLD")
            self.assertFalse(check["execution"])

    def test_entire_interval_not_just_the_last_day(self):
        case = parse(resource("rebate-case.json"))
        raw = raw_resource("registry.json")
        data = raw_resource("rebate.csv")
        v = verify(case, raw, digest(raw), data)
        self.assertEqual(v["context"]["period_from"], "2026-04-01")
        self.assertEqual(v["verdict"], "PASS")
        row = next(r for r in self.reg["rules"] if r["id"] == "RB")
        april = dict(row, version="1", through="2026-04-30")
        may = dict(row, **{"from": "2026-05-01"})
        for rows in ([may], [april, may], [april, row], [april]):
            r = dump({"rules":rows}).encode()
            self.assertEqual(verify(case, r, digest(r), data)["verdict"], "HOLD")
        exact = dict(row, through="2026-06-30", **{"from": "2026-04-01"})
        r = dump({"rules":[exact]}).encode()
        self.assertEqual(verify(case, r, digest(r), data)["verdict"], "PASS")
        self.assertEqual(verify(dict(case, period_from="2026-07-01"), r, digest(r), data)["verdict"], "HOLD")

    def test_uppercase_and_corrupted_pins(self):
        case = parse(resource("rebate-case.json"))
        reg = raw_resource("registry.json")
        data = raw_resource("rebate.csv")
        case["source_sha256"] = digest(data).upper()
        self.assertEqual(verify(case,reg,digest(reg).upper(),data)["verdict"], "PASS")
        for pin in ("A"*64, digest(reg)[:-1], digest(reg)+"a", "G"*64):
            self.assertEqual(verify(case,reg,pin,data)["verdict"], "HOLD")
        self.assertEqual(verify(dict(case,source_sha256="BAD"),reg,digest(reg),data)["verdict"], "HOLD")

    def test_conflict_and_duplicates(self):
        clone = deepcopy(self.rule)
        self.reg["rules"].append(clone)
        self.assertEqual(self.decide()["verdict"], "HOLD")
        clone.update(version="23", test={"op": "le", "value": "0"})
        result = self.decide(required_rule={"id": "W18", "version": "2"})
        self.assertEqual(result["verdict"], "CONFLICT")
        self.assertFalse(result["execution"])
        clone["status"] = "draft"
        self.assertEqual(self.decide()["verdict"], "FAIL")
        self.assertEqual(self.decide(required_rule={"id": "W18", "version": "23"})["verdict"], "HOLD")

    def test_approval_and_withdrawal_same_identity(self):
        case = parse(resource("rebate-case.json"))
        entry = self.reg["rules"][2]
        def check_extra(extra):
            raw = dump({"rules": [extra, entry]}).encode()
            return verify(case, raw, digest(raw), raw_resource("rebate.csv"))
        for status in ("withdrawn", "draft", "pending"):
            self.assertEqual(check_extra(dict(entry, status=status))["verdict"], "HOLD")
        self.assertEqual(check_extra(dict(entry, version="1", status="withdrawn"))["verdict"], "PASS")
        self.assertEqual(check_extra(dict(entry, version="1", through="2026-05-31"))["verdict"], "HOLD")
        self.assertEqual(check_extra(dict(entry, version="1", through="2026-03-31"))["verdict"], "PASS")
        self.assertEqual(check_extra(dict(entry, version="3", scope="Direct sales"))["verdict"], "PASS")

    def test_inactive_incomplete_and_possible_identity_collision(self):
        self.reg["rules"].append({})
        for status in ("draft", "withdrawn"):
            for changes, want in [({"id": "other", "scope": "TBD"}, "FAIL"),
                                  ({"id": "other", "metric": None}, "FAIL"),
                                  ({"id": "TBD"}, "FAIL"), ({"version": "?"}, "FAIL"),
                                  ({"scope": "Unknown"}, "HOLD"), ({"metric": None}, "HOLD"),
                                  ({"scope": "Another statement"}, "FAIL"), ({}, "HOLD")]:
                with self.subTest(status=status, fields=changes):
                    self.reg["rules"][-1] = dict(self.rule, status=status, **changes)
                    got = self.decide()
                    self.assertEqual(got["verdict"], want)
                    self.assertEqual(got["screening"][-1]["finding"], status)
                    self.reg["rules"].reverse()
                    raw = dump(self.reg).encode()
                    self.assertEqual(verify(self.case, raw, digest(raw), self.data)["verdict"], want)
                    self.reg["rules"].reverse()
        self.reg["rules"][-1] = dict(self.rule, id="another", scope="TBD")
        self.assertEqual(self.decide()["verdict"], "HOLD")

    def test_ambiguous_versions_are_not_contradictions(self):
        second = dict(self.rule, version="5")
        self.reg["rules"].append(second)
        for extra in ({}, {"exceptions": None}, {"test": {"op": "judgment"}},
                      {"formula": None}, {"units": {}}, {"constants": {"east_before_y": "25"}}):
            with self.subTest(extra=extra):
                self.reg["rules"][-1] = dict(second, **extra)
                got = self.decide()
                self.assertEqual(got["verdict"], "HOLD")
                self.assertEqual(len(got["alternatives"]), 2)
                self.assertFalse(got["execution"])
        self.reg["rules"][-1] = dict(second, test={"op": "le", "value": "0"})
        got = self.decide()
        self.assertEqual(got["verdict"], "CONFLICT")
        self.assertEqual([x["verdict"] for x in got["alternatives"]], ["FAIL", "PASS"])

    def test_distinct_thresholds_even_if_same_outcome(self):
        self.reg["rules"].append(dict(self.rule, version="3", test={"op": "gt", "value": "1"}))
        got = self.decide()
        self.assertEqual([x["verdict"] for x in got["alternatives"]], ["FAIL", "FAIL"])
        self.assertEqual(got["verdict"], "CONFLICT")
        self.reg["rules"][-1]["test"]["value"] = "0.00"
        self.assertEqual(self.decide()["verdict"], "HOLD")

    def test_hash_diagnostics(self):
        raw = raw_resource("registry.json")
        for bad in ("", "x"*64, "F"*63):
            got = verify(self.case, raw, bad, self.data)
            self.assertIn("Malformed register", got["reason"])
            got = verify(dict(self.case, source_sha256=bad), raw, digest(raw), self.data)
            self.assertIn("Malformed source", got["reason"])
        self.assertIn("reconcile", verify(self.case, raw, "F"*64, self.data)["reason"])
        p = parse(resource("fx-plan.json"))
        pin = plan(p)["plan_sha256"]
        self.assertTrue(plan(p, frozen_sha256=pin.upper())["pin_checked"])
        with self.assertRaisesRegex(ValueError, "Malformed frozen"):
            plan(p, frozen_sha256=pin[:-1])
        with self.assertRaisesRegex(ValueError, "differs"):
            plan(p, frozen_sha256="F"*64)

    def test_rounding_at_strict_half(self):
        # Actual 14.5 is reported as 15 under half-up, 14 under ties-to-even.
        data = b"id,amount,unit\nbase,8000,USD\nend,9160,USD\n"
        for mode, result in [("half_up", "PASS"), ("half_even", "FAIL")]:
            change = dict(units={"base": "USD", "end": "USD"},
                          formula={"op": "change_pct", "args": ["base","end"]},
                          test={"op": "reported", "places": 0, "rounding": mode})
            got = self.decide(change, data, unit="%", asserted="15")
            self.assertEqual(got["verdict"], result)
            self.assertEqual(got["exact"], "29/2")

    def test_missing_or_changed_evidence(self):
        raw = raw_resource("registry.json")
        for r, pin, s in ((None, None, self.data), (raw, None, self.data),
                          (raw+b" ", digest(raw), self.data), (raw, digest(raw), None),
                          (raw, digest(raw), self.data+b" ")):
            got = verify(self.case, r, pin, s)
            self.assertEqual(got["verdict"], "HOLD")
            self.assertFalse(got["execution"])
        for field in self.case:
            incomplete = dict(self.case)
            del incomplete[field]
            self.assertEqual(verify(incomplete, raw, digest(raw), self.data)["verdict"], "HOLD")

    def test_missing_collections_even_on_a_reconciled_digest(self):
        case = parse(resource("fx-case.json"))
        raw = raw_resource("registry.json")
        data = b"\n".join(r for r in raw_resource("fx.csv").splitlines() if b"receipt" not in r)
        case["source_sha256"] = digest(data)
        got = verify(case, raw, digest(raw), data)
        self.assertEqual(got["missing"], ["receipt_1", "receipt_2"])
        self.assertEqual(got["verdict"], "HOLD")

    def test_reordered_and_malformed_observations(self):
        rows = self.data.splitlines()
        reversed_rows = b"\n".join([rows[0], *reversed(rows[1:])])
        self.assertEqual(self.decide(data=reversed_rows)["exact"], "-1")
        for raw in (self.data+b"other,3,people\n", self.data+rows[1], self.data.replace(b",65,", b",260,"),
                    self.data.replace(b",40,", b",40.5,"), self.data.replace(b",200,", b",0,"),
                    self.data.replace(b"people", b"USD"), self.data.replace(b",40,", b",,"),
                    self.data.replace(b",40,", b",=10+30,")):
            with self.subTest(raw=raw):
                self.assertEqual(self.decide(data=raw)["verdict"], "HOLD")

    def test_safe_typed_inputs(self):
        for bad in (0, 1, "false", [], "TRUE", {}):
            self.assertEqual(self.decide(asserted=bad)["verdict"], "HOLD")
        self.assertEqual(self.decide(unit="%")["verdict"], "HOLD")
        self.assertEqual(self.decide({"formula": {"op": "exec", "args": ["text"]}})["verdict"], "HOLD")
        self.assertEqual(self.decide({"exclude": {"x": "hidden row"}})["verdict"], "HOLD")
        self.assertEqual(self.decide({"test": {"op": "gt", "value": -1.2}})["verdict"], "HOLD")
        self.assertEqual(self.decide({"test": {"op": "lt", "value": "-0.999999999999"}})["verdict"], "PASS")

    def test_overstatement_and_pinned_rate(self):
        case = parse(resource("rebate-case.json"))
        raw = raw_resource("registry.json")
        data = raw_resource("rebate.csv")
        case["asserted"] = "2400"
        r = verify(case, raw, digest(raw), data)
        self.assertEqual((r["verdict"], r["result"]["reported_minus_display"]), ("FAIL", "400"))
        altered = data.replace(b"0.02", b"0.024")
        case["source_sha256"] = digest(altered)
        self.assertEqual(verify(case, raw, digest(raw), altered)["verdict"], "HOLD")

    def test_cli_external_register(self):
        with TemporaryDirectory() as root:
            source = Path(root)/"input.csv"
            source.write_bytes(self.data)
            reg = Path(root)/"rules.json"
            reg.write_bytes(raw_resource("registry.json"))
            item = Path(root)/"request.json"
            item.write_text(dump(self.case), encoding="utf8")
            args = ["verify-rule", str(item), "--register", str(reg), "--source", str(source)]
            self.assertEqual(check_cli(args, 2)["verdict"], "HOLD")
            args += ["--pin", digest(reg.read_bytes())]
            self.assertEqual(check_cli(args, 1)["exact"], "-1")
            reg.write_bytes(reg.read_bytes()+b" ")
            self.assertEqual(check_cli(args, 2)["verdict"], "HOLD")


class PilotControls(TestCase):
    def test_facility_evidence_witnesses(self):
        # K1 North Works, K2 N. Works, K3 Basin Plant. One site per
        # certificate on a complete roster. A site may have several.
        def decide(mappings):
            possible = {len(set(ids)) == 3 for ids in mappings}
            return "PASS" if possible == {True} else "FAIL" if possible == {False} else "HOLD"
        aliases = [("N", "N", "B"), ("N", "N2", "B")]
        no_crosswalk = [("X", "X", "X"), ("X", "Y", "Z")]
        self.assertEqual(decide(aliases), "HOLD")
        self.assertEqual(decide(no_crosswalk), "HOLD")
        self.assertEqual(decide([aliases[1]]), "PASS")
        self.assertEqual(decide([aliases[0]]), "FAIL")

    def test_west_price_boundary(self):
        # Card W section 3. Net prices weighted at the same April quantities.
        def net(prices, deductions):
            return sum(q*(p-d) for q,p,d in zip((1300,500), prices, deductions))
        old = net((50,80), (2,4))
        new = net((53,82), (3,5))
        self.assertEqual((old, new), (100400, 103500))
        def grows(amount):
            return (amount-old)*100 >= old*3
        self.assertTrue(grows(new))
        self.assertTrue(grows(103412))
        self.assertFalse(grows(103411))
