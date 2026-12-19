"""Procedures must test their own data. The outcome cannot depend on checklist order."""
from copy import deepcopy
from unittest import TestCase
from .evidence import packaged
from .linked_tests import mutated
from .scope_tests import single


def depot(name):
    case = single("procedure", "every")
    carrier = case["sources"]["carrier"]
    gate = case["sources"]["depot"]
    gate.update(file="observed.csv", sha256="0" * 64, coverage=deepcopy(carrier["coverage"]))
    data = {}
    head, *body = packaged(carrier["file"]).decode("utf-8-sig").splitlines()
    first = body[0].split(",")
    other = body[-1].split(",")

    def measurement(value):
        return ",".join(first[:-2] + [value, first[-1]])

    if name in ("all_blank", "optional_blank", "either", "together"):
        body = [",".join(r.split(",")[:-2] + ["", first[-1]]) for r in body]
    elif name == "some_blank":
        body[0] = measurement("")
    elif name == "no_rows":
        body.clear()
    elif name == "absent":
        body.pop(0)
    elif name == "extra":
        body.append("D-C," + ",".join(first[1:]))
    elif name == "wrong_unit":
        body[0] = body[0].replace(first[-1], "local")
    elif name in ("depot_late", "depot_equal", "both_late", "separate_gap"):
        body[0] = measurement("620" if name == "depot_equal" else "659")
        if name in ("both_late", "separate_gap"):
            data[carrier["file"]] = ("\n".join([head, *body]) + "\n").encode()
        if name == "separate_gap":
            body[-1] = ",".join(other[:-2] + ["", other[-1]])
    elif name != "happy":
        series = {"repeated": ("619", "619"), "opposite": ("619", "659"),
                  "opposite_invalid": ("619", "659", "1440"), "invalid_first": ("1440", "659", "619"),
                  "interleaved": ("619", "", "659"), "optional_dispute": ("619", "659", "1440")}
        body = [measurement(v) for v in series[name]] + body[1:]
    if name.startswith("optional_"):
        del case["user"]
    elif name in ("either", "together"):
        case["user"][0]["evidence"] = [["carrier"], ["depot"]] if name == "either" else [["carrier", "depot"]]
        case["user"][0]["text"] = "Use either complete register." if name == "either" else "Compare both registers."
    data["observed.csv"] = ("\n".join([head, *body]) + "\n").encode()
    return mutated(case, data)


def readings(name):
    case = single(kind="every")
    main = case["checks"][0]
    base = case["sources"]["carrier"]
    case.update(mode="compare", user=[])
    data = {}
    late = packaged("switched.csv")
    ok = packaged("certified.csv")
    if name == "rejection":
        data[base["file"]] = late
    for letter in (["A"] if name.startswith("only_") else ["A", "B"]):
        slot = "reading_" + letter
        criterion = "Check exactly the time recorded by clock " + letter + "."
        action = dict(id="U" + letter, text=criterion, relation="incompatible", criterion=criterion,
                      maps_to=main["id"])
        case["user"].append(action)
        if letter == "A" and name.startswith("missing_"):
            continue
        item = dict(main, criterion=criterion, id=slot, inputs=[slot])
        case["checks"].append(item)
        case["sources"][slot] = dict(base, origin="Source " + letter, locator="Separate timestamp " + letter,
                                    file=slot + ".csv")
        fail = name == "rejection" or (letter == "A" and name in ("divergent", "reverse", "only_other"))
        data[slot + ".csv"] = late if fail else ok
        action.update(reading=slot, evidence=[[slot]])
    if name in ("reverse", "missing_last"):
        case["user"].reverse()
    return mutated(case, data)


def specimen(key):
    if key in ("divergent", "reverse", "agreement", "rejection", "missing_first", "missing_last", "only_first", "only_other"):
        return readings(key)
    return depot(key)


class BoundaryTests(TestCase):
    def test_no_comparison_without_unique_usable_measurements(self):
        for k in ("all_blank", "some_blank", "no_rows", "absent", "extra", "repeated", "wrong_unit", "together"):
            with self.subTest(k=k):
                r = specimen(k)
                self.assertEqual((r["finding"], r["procedures"], r["verdict"]), ("PASS", "OPEN", "HOLD"))
                self.assertEqual(r["user_checks"][0]["performed_on"], [])

    def test_boundaries_apply_to_relevant_route(self):
        for k, duty in (("optional_blank", "NONE"), ("either", "DONE"), ("happy", "DONE")):
            r = specimen(k)
            self.assertEqual((r["finding"], r["procedures"], r["verdict"]), ("PASS", duty, "PASS"))

    def test_opposition_survives_an_extra_invalid_row(self):
        for k in ("opposite", "opposite_invalid", "invalid_first", "interleaved", "optional_dispute"):
            with self.subTest(k=k):
                r = specimen(k)
                duty = "NONE" if k.startswith("optional") else "OPEN"
                self.assertEqual((r["finding"], r["procedures"], r["verdict"]), ("CONFLICT", duty, "CONFLICT"))
                self.assertEqual(len(r["checks"][0]["disputed_keys"]), 1)
                row = r["checks"][0]["routes"][1]["rows"][0]
                self.assertIn("Opposing", row["reason"])
                if k != "opposite":
                    self.assertIn("line", row["reason"])

    def test_adverse_outcome_and_procedure_completion(self):
        for k, verdict, duty in (("depot_late", "CONFLICT", "DONE"), ("depot_equal", "CONFLICT", "DONE"),
                                 ("both_late", "FAIL", "DONE"), ("separate_gap", "FAIL", "OPEN")):
            r = specimen(k)
            self.assertEqual((r["finding"], r["procedures"], r["verdict"]), (verdict, duty, verdict))

    def test_competing_readings_fold_by_condition(self):
        for k in ("divergent", "reverse", "missing_first", "missing_last", "agreement", "rejection",
                  "only_first", "only_other"):
            with self.subTest(k=k):
                r = specimen(k)
                state = {"agreement": "PASS", "rejection": "FAIL", "only_first": "PASS"}.get(k, "HOLD")
                duty = "OPEN" if k.startswith("missing") else "DONE"
                self.assertEqual((r["finding"], r["procedures"], r["verdict"]), (state, duty, state))
                self.assertTrue(all(x["combined"] == state for x in r["readings"]))
                self.assertEqual(r["joint_findings"], {"service": state})
                self.assertEqual(len(r["readings"]), 1 if k.startswith("only") else 2)

    def test_anchor_mismatch_has_no_time_verdict(self):
        from .scope_tests import scenario
        r = scenario("overwritten")
        self.assertIn("digests differ", r["comparison"])
        self.assertNotIn("after disclosure", r["comparison"])
        self.assertEqual(r["verdict"], "HOLD")
