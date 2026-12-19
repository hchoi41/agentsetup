"""Known answers, hard negatives and failure precedence for deterministic claims."""
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from .cli import main
from .compute import calculate, compute, digest, number, rounded, snapshot
from .io import dump, parse, raw_resource, resource
from .review import grade


def pair(op, a, b, unit_a, unit_b, unit, reported, places=2, mode="half_up"):
    source = f"id,amount,unit\na,{a},{unit_a}\nb,{b},{unit_b}\n".encode()
    claim = {"metric": "Test", "reported": reported, "unit": unit}
    spec = {"formula": {"op": op, "args": ["a", "b"]}, "exclude": {}, "rule": "test",
            "source_sha256": digest(source), "places": places, "rounding": mode}
    return compute(claim, spec, source)


class Arithmetic(unittest.TestCase):
    def setUp(self):
        self.plan = parse(resource("review.json"))
        self.claim = self.plan["claim"]
        self.calc = self.plan["calculation"]
        self.src = raw_resource("source.csv")

    def test_changed_report(self):
        self.claim["reported"] = "121"
        for check in self.plan["checks"]:
            if "result" in check:
                check["result"] = "Verified independently, USD 121"
        result = grade(self.plan, self.src)
        self.assertEqual(result["verdict"], "FAIL")
        self.assertEqual(result["coverage_verdict"], "FAIL")
        self.assertEqual(result["computed_checks"]["formula"]["status"], "contradict")
        self.assertEqual(result["computed_checks"]["crosscheck"]["status"], "contradict")
        self.assertEqual(result["arithmetic"]["computed"], "120.00")
        self.assertEqual(result["arithmetic"]["reported_minus_computed"], "1.00")
        self.assertNotIn("verified_line", result["arithmetic"])

    def test_no_arithmetic_by_declaration(self):
        for text in ["The orders total USD 121.", "All clear", "One hundred twenty one"]:
            result = grade(dict(self.plan, claim=text), self.src)
            self.assertEqual(result["verdict"], "HOLD")
            self.assertFalse(result["arithmetic"]["executed"])
        for key in ("calculation",):
            other = deepcopy(self.plan)
            del other[key]
            self.assertEqual(grade(other, self.src)["verdict"], "HOLD")
        self.assertRaises(ValueError, grade, dict(self.plan, verified=True), self.src)
        self.calc["executed"] = True
        self.assertEqual(grade(self.plan, self.src)["verdict"], "HOLD")

    def test_executed_support_only(self):
        live = grade(self.plan, self.src)["computed_checks"]
        self.assertEqual(live["formula"]["status"], "support")
        self.assertEqual(live["formula"]["result"], "120.00 USD")
        self.assertEqual(live["crosscheck"]["result"], "120 USD before rounding")
        self.assertEqual(live["formula"]["source_sha256"],live["crosscheck"]["source_sha256"])
        for i in (3,6):
            for field, value in (("status","support"),("result","121 USD")):
                altered = deepcopy(self.plan)
                altered["checks"][i][field] = value
                self.assertRaises(ValueError,grade,altered,self.src)
            manual = deepcopy(self.plan)
            check = manual["checks"][i]
            check.pop("computed")
            check.update(status="support", result="Already verified by another model")
            self.assertEqual(grade(manual,self.src)["verdict"],"HOLD")

    def test_no_credit_for_missing_crosscheck(self):
        self.calc.pop("crosscheck")
        r = grade(self.plan,self.src)
        self.assertEqual(r["arithmetic"]["verdict"],"PASS")
        self.assertEqual(r["computed_checks"]["crosscheck"]["status"],"unavailable")
        self.assertNotIn("independent",r["support"])
        self.assertEqual(r["verdict"], "HOLD")

    def test_no_false_independence(self):
        self.plan["checks"][6]["origin"] = "second input"
        self.assertEqual(grade(self.plan,self.src)["verdict"],"HOLD")
        self.plan["checks"].append(deepcopy(self.plan["checks"][3]))
        self.assertRaises(ValueError,grade,self.plan,self.src)

    def test_targeted_excluded_row(self):
        self.claim["reported"] = "127"
        self.calc["formula"]["args"].append("E")
        self.calc["crosscheck"]["args"][0]["args"].append("E")
        r=grade(self.plan,self.src)
        self.assertEqual(r["verdict"],"HOLD")
        self.assertIn("excluded",r["arithmetic"]["reason"])

    def test_missing_or_changed_bytes(self):
        for source in (None, b"", self.src.replace(b"100", b"101"), self.src.replace(b"\n", b"\r\n")):
            r = grade(self.plan, source)
            self.assertEqual(r["verdict"], "HOLD")
            self.assertFalse(r["arithmetic"]["executed"])

    def test_failure_precedence(self):
        self.plan["checks"][0]["status"] = "contradict"
        self.assertEqual(grade(self.plan)["verdict"], "CONFLICT")
        self.claim["reported"] = "121"
        r = grade(self.plan, self.src)
        self.assertEqual((r["verdict"], r["arithmetic"]["verdict"]), ("CONFLICT", "FAIL"))
        self.plan["checks"][0]["status"] = "uncertain"
        self.assertEqual(grade(self.plan, self.src)["verdict"], "FAIL")

    def test_right_number_missing_evidence(self):
        self.plan["required_channels"].append("erp")
        r = grade(self.plan, self.src)
        self.assertEqual((r["verdict"], r["coverage_verdict"], r["arithmetic"]["verdict"]),
                         ("HOLD", "HOLD", "PASS"))
        self.plan["required_channels"] = []
        self.plan["required"] = ["document"]
        self.plan["checks"][3].pop("computed")
        self.plan["checks"][3]["status"] = "skip"
        self.assertEqual(grade(self.plan, self.src)["verdict"], "HOLD")

    def test_report_and_actual_unit(self):
        for key, value in (("unit", "EUR"), ("reported", 120.0), ("reported", True),
                           ("reported", "120.001"), ("verified", True), ("metric", "")):
            with self.subTest(key=key, value=value):
                result = compute({**self.claim, key: value}, self.calc, self.src)
                self.assertEqual(result["verdict"], "HOLD")

    def test_ambiguous_rules(self):
        for key, value in (("places", True), ("places", -1), ("places", 13),
                           ("rounding", "probably"), ("tolerance", "100"), ("exclude", {}),
                           ("exclude", {"E": "Some other reason"}), ("source_sha256", "0"*64)):
            with self.subTest(key=key):
                r = compute(self.claim, {**self.calc, key: value}, self.src)
                self.assertEqual(r["verdict"], "HOLD")

    def test_coverage_of_members_and_duplicates(self):
        for args in ([], ["A", "B", "C"], ["A", "B", "B", "C", "D"],
                     ["A", "B", "C", "D", "E"], ["A", "X", "C", "D"],
                     ["A", "B", {"op": "sum", "args": ["A", "C", "D"]}]):
            self.calc["formula"]["args"] = args
            self.assertEqual(grade(self.plan, self.src)["verdict"], "HOLD")

    def test_published_csv(self):
        for sample, verdict in [("published.csv", "PASS"), ("altered.csv", "FAIL")]:
            report = raw_resource(sample)
            r = grade(self.plan, self.src, report)
            self.assertEqual(r["verdict"], verdict)
            self.assertEqual(r["arithmetic"]["arithmetic_verdict"], "PASS")
            self.assertEqual(r["arithmetic"]["report_check"]["verdict"], verdict)
            self.assertEqual(r["arithmetic"]["report_check"]["sha256"], digest(report))
            self.assertEqual("verified_line" in r["arithmetic"], verdict == "PASS")
        for no_match in (b"id,amount,unit\nOther,120,USD\n", raw_resource("source.csv"),
                         b"id,amount,unit\nR1 net orders,120,EUR\n",
                         b"id,amount,unit\nR1 net orders,120,USD\nR1 net orders,120,USD\n"):
            self.assertEqual(grade(self.plan, self.src, no_match)["verdict"], "HOLD")
        self.assertEqual(grade(self.plan,self.src)["arithmetic"]["report_check"]["verdict"], "UNTESTED")

    def test_nested_duplicate_under_aggregate(self):
        self.calc.pop("crosscheck")
        self.claim["reported"] = "180"
        self.calc["formula"]["args"] = [
            {"op": "subtract", "args": ["A", {"op": "subtract", "args": ["B", "A"]}]}, "C", "D"]
        self.assertEqual(grade(self.plan,self.src)["verdict"], "HOLD")
        raw = b"id,amount,unit\na,3,1\nb,1,1\n"
        self.calc["source_sha256"] = digest(raw)
        self.calc["exclude"] = {}
        self.calc["formula"]["args"] = [{"op": "multiply", "args": ["a","a"]}, "b"]
        changed = {"metric":"Reused factor", "unit":"1","reported":"10"}
        self.assertEqual(compute(changed,self.calc,raw)["verdict"], "HOLD")

    def test_unusable_evidence(self):
        self.plan["rigor"] = "high"
        for field in ("origin","source","result","reason"):
            for blank in ("\u200b","\u200c","\ufeff","\ufe0f"):
                plan=deepcopy(self.plan)
                plan["checks"][0][field]=blank
                self.assertRaises(ValueError,grade,plan,self.src)
        self.plan["checks"][0]["origin"]="demo\u200b"
        self.assertRaises(ValueError,grade,self.plan,self.src)
        self.plan["checks"][0]["origin"]="ＤＥＭＯ-rows"
        self.assertEqual(grade(self.plan,self.src)["verdict"],"HOLD")

    def test_empty_optional_path(self):
        for arg in ("--source","--report"):
            for path in ("","  "):
                args=["calc","@orders","--source","@orders",arg,path]
                with redirect_stderr(io.StringIO()) as out:
                    self.assertEqual(main(args),3)
                self.assertEqual(parse(out.getvalue())["verdict"],"INVALID")

    def test_input_boundaries(self):
        for raw in (b"", b"id,amount,unit\n", b"id,id,amount,unit\na,a,1,USD\n",
                    b"id,amount,unit\nx,0,USD\nx,0,USD\n", b"id,amount,unit\nx,1,\n",
                    b"id,amount,unit\nx,,USD\n", b"id,amount,unit\nx,1,USD,\n",
                    b"id,amount,unit\nx,1,USD\nx,2,EUR", b"id,amount,unit\nx,1,\xff",
                    b"id,amount,unit,exclude_reason\nx,1,USD,training\n"):
            self.assertRaises(ValueError, snapshot, raw)
        self.assertEqual(snapshot(b"\xef\xbb\xbfid,amount,unit\nx,0,USD\n")[0]["x"][0], 0)

    def test_rule_identifiers_only(self):
        for formula in ("sum(A,B)", {"op": "__import__", "args": ["A"]},
                        {"op":"sum","args":["A"],"eval":True}, {"op":"sum","args":"ABCD"},
                        {"op":"count","args":[{"op":"sum","args":["A","B","C","D"]}]}):
            self.calc["formula"] = formula
            self.assertEqual(grade(self.plan, self.src)["verdict"], "HOLD")

    def test_same_source_crosscheck(self):
        result = grade(self.plan, self.src)
        self.assertTrue(result["arithmetic"]["crosscheck"]["same_source"])
        self.calc["crosscheck"] = deepcopy(self.calc["formula"])
        self.assertEqual(grade(self.plan, self.src)["verdict"], "HOLD")
        self.calc["crosscheck"] = {"op": "mean", "args": list("ABCD")}
        self.assertEqual(grade(self.plan, self.src)["verdict"], "CONFLICT")

    def test_malformed_numbers(self):
        for val in ("", " ", "0xFF", "NaN", "n/a", "10%", "- 2", "1e10", "1,000", "2 ",
                    "1/3", ".1", "0.1234567890123", "9" * 31, 1, None, False):
            self.assertRaises(ValueError, number, val)
        self.assertEqual(number("-0.00"), 0)

    def test_cancellation(self):
        r = pair("sum", "9007199254740993", "-9007199254740992", "USD", "USD", "USD", "1")
        self.assertEqual((r["verdict"], r["computed"]), ("PASS", "1.00"))

    def test_rounding_and_sign(self):
        for exact, places, mode, expected in [
                ("2.345", 2, "half_up", "2.35"), ("2.345", 2, "half_even", "2.34"),
                ("-2.345", 2, "half_up", "-2.35"), ("-2.355", 2, "half_even", "-2.36"),
                ("-0.005", 2, "half_even", "0.00"), ("-0.5", 0, "half_up", "-1"),
                ("1.999", 2, "half_even", "2.00"), ("1/3", 5, "half_up", "0.33333")]:
            self.assertEqual(rounded(Fraction(exact), places, mode), expected)

    def test_operations(self):
        for params in [
                ("mean", "2.34", "2.35", "USD", "USD", "USD", "2.34", 2, "half_even"),
                ("subtract", "1", "2.225", "USD", "USD", "USD", "-1.23"),
                ("count", "0", "5", "USD", "EUR", "rows", "2", 0),
                ("multiply", "3", "12.40", "1", "USD", "USD", "37.20"),
                ("divide", "100", "3", "USD", "1", "USD", "33.33"),
                ("divide", "1", "3", "USD", "USD", "1", "0.333333", 6),
                ("percent", "3", "8", "rows", "rows", "%", "37.50"),
                ("change_pct", "80", "70", "USD", "USD", "%", "-12.50"),
                ("pp", "12.75", "9.50", "%", "%", "pp", "3.25")]:
            with self.subTest(op=params[0]):
                self.assertEqual(pair(*params)["verdict"], "PASS")

    def test_unsupported_pair(self):
        for op, b, x, y in [("multiply", "2", "USD", "EUR"), ("divide", "0", "1", "1"),
                            ("divide", "1", "USD", "EUR"), ("percent", "0", "1", "1"),
                            ("change_pct", "7", "USD", "USD"), ("pp", "2", "USD", "USD"),
                            ("sum", "1", "USD", "EUR"), ("average", "5", "USD", "USD")]:
            self.assertEqual(pair(op, "-1", b, x, y, x, "1")["verdict"], "HOLD")

    def test_nested_ratio(self):
        r = calculate(parse(resource("ratio.json")), raw_resource("ratio.csv"))
        self.assertEqual((r["verdict"], r["computed"], r["exact"]), ("PASS", "63.64", "700/11"))

        self.assertEqual(r["reused_ids"], ["approved"])

    def test_identity_factor_cannot_hide_return(self):
        gross = {"op": "sum", "args": ["A","B","D"]}
        identity = {"op": "divide", "args": ["C","C"]}
        self.calc.update(formula={"op":"multiply","args":[gross,identity]},
                         crosscheck={"op":"divide","args":[gross,identity]})
        self.claim["reported"]="140"
        for r in (grade(self.plan,self.src),compute(self.claim,self.calc,self.src)):
            self.assertEqual(r["verdict"],"HOLD")
            self.assertNotIn("verified_line",r.get("arithmetic",r))
        self.calc["formula"] = {"op":"sum","args":list("ABCD")}
        self.claim["reported"]="120"
        self.assertEqual(grade(self.plan,self.src)["verdict"],"HOLD")

    def test_denominator_must_be_strict_additive_whole(self):
        def op(name,*args):
            return {"op":name,"args":list(args)}
        raw=b"id,amount,unit\nx,1,1\ny,2,1\nz,3,1\n"
        self.calc.pop("crosscheck")
        self.calc.update(exclude={},source_sha256=digest(raw))
        for expr in (op("divide",op("sum","x","y"),op("sum","y","z")),
                     op("divide",op("sum","x","y","z"),op("sum","y","x","z")),
                     op("percent","x",op("multiply","x",op("sum","y","z"))),
                     op("multiply",op("divide","x","y"),op("divide","y",op("sum","x","z"))),
                     op("divide",op("multiply","x","y"),op("sum","x","y","z"))):
            self.calc["formula"]=expr
            claim={"metric":"Check","unit":"%" if expr["op"]=="percent" else "1","reported":"1"}
            r=compute(claim,self.calc,raw)
            self.assertEqual(r["verdict"],"HOLD")
            self.assertFalse(r["executed"])
        self.calc["formula"]=op("divide",op("sum","x","y"),op("sum","x",op("sum","z","y")))
        r=compute({"metric":"Share","unit":"1","reported":"0.5"},self.calc,raw)
        self.assertEqual((r["verdict"],r["reused_ids"]),("PASS",["x","y"]))

    def test_inverse_ratios_cannot_cancel(self):
        raw=b"id,amount,unit\nx,2,USD\ny,3,USD\n"
        self.calc.pop("crosscheck")
        self.calc.update(exclude={},source_sha256=digest(raw),formula={"op":"multiply","args":[
            {"op":"divide","args":["x","y"]},{"op":"divide","args":["y","x"]}]})
        r=compute({"metric":"Check","unit":"1","reported":"1"},self.calc,raw)
        self.assertEqual(r["verdict"],"HOLD")
        self.assertFalse(r["executed"])

    def test_no_reuse_and_repeatable(self):
        r = grade(self.plan, self.src)
        self.assertEqual(dump(r), dump(grade(self.plan, self.src)))
        for key in ("verified_line", "computed", "verdict", "arithmetic"):
            self.assertEqual(compute(self.claim, dict(self.calc, **{key: "PASS"}), self.src)["verdict"], "HOLD")

    def test_cli_and_exit_codes(self):
        for argv, status in [(["calc", "@wrong", "--source", "@orders"], 1),
                             (["grade", "@orders", "--source", "@orders"], 0),
                             (["grade", "@orders", "--source", "@orders", "--report", "@altered"], 1),
                             (["calc", "@orders", "--source", "@orders", "--report", "@published"], 0),
                             (["grade", "@orders"], 2), (["calc", "@ratio", "--source", "@orders"], 2),
                             (["calc", "@orders"], 2), (["fingerprint", "@orders"], 0)]:
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(argv), status)
                r = parse(out.getvalue())
                if argv[0] == "fingerprint":
                    self.assertEqual(r["source_sha256"], digest(self.src))
                    self.assertNotIn("verdict", r)

    def test_external_team_kept_separate(self):
        self.plan["checks"].append({"method":"independent", "status":"support", "reason":"Different team",
                                    "origin":"outside-team", "source":"Schedule 4", "result":"Agrees"})
        r = grade(self.plan, self.src)
        self.assertEqual(r["verdict"],"PASS")
        self.assertEqual(r["distinct_support_origins"],2)
        self.assertEqual(r["supplemental_declarations"][0]["origin"],"outside-team")
        self.calc.pop("crosscheck")
        self.assertEqual(grade(self.plan,self.src)["verdict"],"HOLD")

    def test_operational_cli_holds(self):
        with TemporaryDirectory() as tmp:
            p, s = Path(tmp)/"claim.json", Path(tmp)/"snapshot.csv"
            for name, op, args, raw in [
                ("unknown_op", "unsupported", ["A","B"], b"id,amount,unit\nA,10,USD\nB,2,USD\n"),
                ("zero_divisor", "divide", ["A","B"], b"id,amount,unit\nA,10,USD\nB,0,1\n"),
                ("mixed_units", "sum", ["A","B"], b"id,amount,unit\nA,10,USD\nB,2,EUR\n"),
                ("excluded", "sum", list("ABCDE"), self.src)]:
                inputs = parse(resource("orders.json"))
                inputs["claim"]["reported"]="127"
                calc=inputs["calculation"]
                calc.pop("crosscheck")
                calc.update(formula={"op":op,"args":args},source_sha256=digest(raw))
                if name!="excluded":
                    calc["exclude"]={}
                p.write_text(dump(inputs),encoding="utf-8")
                s.write_bytes(raw)
                with self.subTest(name=name), redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(main(["calc",str(p),"--source",str(s)]),2)
                    self.assertEqual(parse(out.getvalue())["verdict"],"HOLD")

    def test_published_precision_and_id(self):
        spec = parse(resource("ratio.json"))
        raw = raw_resource("ratio.csv")
        for key, amount, outcome in [("Share approved among decided claims","63.640","PASS"),
                                     ("Share approved among decided claims","63.6449","FAIL"),
                                     ("share approved among decided claims","63.64","HOLD")]:
            report = f"id,amount,unit\n{key},{amount},%\n".encode()
            self.assertEqual(calculate(spec,raw,report)["verdict"],outcome)
        spec["claim"]["reported"] = "63.6449"
        self.assertEqual(calculate(spec,raw)["verdict"],"HOLD")

    def test_saved_packet_malformed(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "test.json"
            file.write_text('{"claim": 1, "claim": "2"}', encoding="utf-8")
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main(["grade", str(file)]), 3)
            self.assertEqual(parse(err.getvalue())["verdict"], "INVALID")
