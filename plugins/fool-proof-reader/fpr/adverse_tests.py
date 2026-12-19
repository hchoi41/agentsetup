"""Use all valid observations for disputes, without treating duplicates as verification."""
from copy import deepcopy
from itertools import product
from unittest import TestCase

from .boundary_tests import readings
from .evidence import packaged
from .linked_tests import mutated
from .scope_tests import single, omit

OBSERVATIONS = {
    "twice_late": ("659", "659"), "late_invalid": ("659", "1440"), "invalid_late": ("1440", "659"),
    "late_blank": ("659", ""), "two_lates": ("620", "659"), "no_request_late": ("659", "659"),
    "optional_invalid": ("1440", "659"), "solo_late": ("659", "659"), "solo_mixed": ("659", "1440"),
    "solo_opposed": ("619", "659", "1440"), "split_fails": ("659", "659"), "mirror_early": ("619", "619"),
    "early_invalid": ("619", "1440"), "two_logs": ("659", "659"), "bad_only": ("1440", ""),
    "wrong_scale": ("659", "1440"), "clear": ("619",), "clear_optional": ("",),
    "clear_partial": ("619", "1440"), "valid_stop": ("659",), "separate_failure": ("659", "659")
}
READINGS = {"agree_both": "agreement", "disagree_first": "divergent", "disagree_last": "reverse"}


def inspect_logs(primary, second, request=True, shared_failure=False, bad_unit=False):
    case = single("procedure", "every")
    first = case["sources"]["carrier"]
    backup = case["sources"]["depot"]
    backup.update(file="depot-test.csv", sha256="0" * 64, coverage=deepcopy(first["coverage"]))
    head, key, *others = packaged(first["file"]).decode("utf-8-sig").splitlines()
    if shared_failure:
        others[-1] = others[-1].replace(",629,", ",630,")

    def table(values, wrong=False):
        events = [key.replace(",619,", "," + v + ",") for v in values]
        if wrong:
            events[0] = events[0].replace("UTC_minute_of_day", "kg")
        return ("\n".join([head, *events, *others]) + "\n").encode()

    data = {backup["file"]: table(second, bad_unit)}
    if primary is None:
        omit(first)
    else:
        data[first["file"]] = table(primary)
    if not request:
        del case["user"]
    return mutated(case, data)


def specimen(name):
    if name in READINGS:
        return readings(READINGS[name])
    primary = ("619",)
    if name.startswith("solo_"):
        primary = None
    elif name == "early_invalid":
        primary = ("620",)
    elif name in ("split_fails", "mirror_early", "bad_only", "valid_stop"):
        primary = ("659",)
    elif name == "two_logs":
        primary = ("619", "619")
    requested = name not in ("no_request_late", "optional_invalid", "clear_optional", "clear_partial")
    return inspect_logs(primary, OBSERVATIONS[name], requested, name == "separate_failure", name == "wrong_scale")

class AdverseTests(TestCase):
    def test_incomplete_log_can_dispute_but_cannot_prove(self):
        for name in ("twice_late", "late_invalid", "invalid_late", "late_blank", "two_lates",
                     "no_request_late", "optional_invalid", "solo_opposed", "mirror_early",
                     "early_invalid", "two_logs"):
            with self.subTest(name=name):
                out = specimen(name)
                self.assertEqual(out["verdict"], "CONFLICT")
                check = out["checks"][0]
                self.assertIsNone(check["exception_count"]["exact"])
                self.assertEqual(len(check["disputed_keys"]), 1)
                self.assertTrue(out["evidence_cards"][0]["locations"])
        for name in ("solo_late", "solo_mixed"):
            result = specimen(name)
            self.assertEqual(result["verdict"], "HOLD")
            self.assertIn("possible violation", result["checks"][0]["reason"].lower())
            self.assertEqual(result["checks"][0]["confirmed_counterexamples"], [])

    def test_exact_boundary_is_not_early(self):
        out = specimen("early_invalid")
        first = out["checks"][0]["routes"][0]["rows"][0]
        self.assertEqual(first["observations"], ["620"])
        self.assertEqual(first["limits"], ["620"])
        self.assertEqual(first["verdict"], "FAIL")
        self.assertEqual(out["verdict"], "CONFLICT")

    def test_show_only_the_actual_line_for_each_signal(self):
        from .brief import brief
        from .boundary_tests import depot
        for name, states in (("twice_late", ["FAIL", "FAIL"]),
                             ("late_invalid", ["FAIL", "UNUSABLE"]), ("invalid_late", ["UNUSABLE", "FAIL"]),
                             ("early_invalid", ["PASS", "UNUSABLE"]), ("late_blank", ["FAIL", "UNUSABLE"]),
                             ("opposite_invalid", ["PASS", "FAIL", "UNUSABLE"]),
                             ("invalid_first", ["UNUSABLE", "FAIL", "PASS"])):
            with self.subTest(name=name):
                if name in ("opposite_invalid", "invalid_first"):
                    result, source = depot(name), "observed.csv"
                else:
                    result, source = specimen(name), "depot-test.csv"
                locations = result["evidence_cards"][0]["locations"]
                found = [s for s in locations if s.startswith(source + " line ")]
                self.assertEqual(len(found), len(states))
                for i, (reference, state) in enumerate(zip(found, states), 2):
                    expected = f"{source} line {i} · {state}"
                    if state == "UNUSABLE":
                        self.assertTrue(reference.startswith(expected + " · value line "))
                        self.assertIn(f"line {i} · ", reference[len(expected):])
                    else:
                        self.assertEqual(reference, expected)
                    self.assertIn(reference, brief(result))
                self.assertTrue(all("line 2, 3 ·" not in s for s in locations))

    def test_dispute_includes_a_log_with_no_usable_value_for_the_member(self):
        from .brief import brief
        opposing = ("619", "659")
        for rejected, flip in product((("",), ("1440",), ("1440", "")), (False, True)):
            with self.subTest(rejected=rejected, flip=flip):
                result = inspect_logs(rejected, opposing) if flip else inspect_logs(opposing, rejected)
                self.assertEqual((result["finding"], result["procedures"], result["verdict"]),
                                 ("CONFLICT", "OPEN", "CONFLICT"))
                locations = result["evidence_cards"][0]["locations"]
                self.assertEqual(len(locations), 2 + len(rejected))
                bad, valid = ("certified.csv", "depot-test.csv") if flip else ("depot-test.csv", "certified.csv")
                self.assertIn(valid + " line 2 · PASS", locations)
                self.assertIn(valid + " line 3 · FAIL", locations)
                for line in range(2, 2 + len(rejected)):
                    match = [s for s in locations if s.startswith(f"{bad} line {line} · UNUSABLE · ")]
                    self.assertEqual(len(match), 1)
                    self.assertIn(match[0], brief(result))

    def test_unavailable_log_never_invents_comparisons(self):
        from .case_cli import evaluate_case
        from .brief import brief
        result = evaluate_case("@procedure")
        record = result["user_checks"][0]
        self.assertNotIn("depot · HOLD · depot ·", brief(result))
        self.assertIn("depot · HOLD · Obtain the named record", brief(result))
        self.assertNotIn("depot · depot ·", record["reason"])
        self.assertNotIn("compared", record)
        self.assertEqual(record["status"], "OPEN")

    def test_inspection_coverage(self):
        from .boundary_tests import depot
        for name, n in (("all_blank", 0), ("some_blank", 3), ("absent", 3), ("repeated", 3),
                        ("opposite", 3), ("extra", 4)):
            result = depot(name)["user_checks"][0]
            self.assertEqual(result["compared"], n)
            self.assertIn(str(n) + " of 4 members compared", result["reason"])
            self.assertEqual(result["status"], "OPEN")

    def test_no_clearance_while_request_outstanding(self):
        # Includes unrequested, completed, incomplete, repeated and opposed observations.
        observations = ((), ("619",), ("620",), ("659",), ("",), ("1440",),
                        ("619", "619"), ("659", "659"), ("619", "620"),
                        ("620", "1440"), ("619", "1440"))
        for left, right, request in product(observations, observations, (True, False)):
            with self.subTest(left=left, right=right, request=request):
                result = inspect_logs(left, right, request)
                valid = {int(s) < 620 for s in left + right if s not in ("", "1440")}
                if len(valid) == 2:
                    self.assertEqual(result["finding"], "CONFLICT")
                if result["verdict"] == "PASS":
                    for action in result["user_checks"]:
                        self.assertEqual((action["status"], action["finding"]), ("DONE", "PASS"))
                    self.assertEqual(valid, {True})
                    self.assertIn(("619",), (left, right))
                    if request:
                        self.assertEqual(right, ("619",))

    def test_unaffected_member_can_still_disprove_all(self):
        out = specimen("separate_failure")
        self.assertEqual(out["verdict"], "FAIL")
        count = out["checks"][0]["exception_count"]
        self.assertEqual(count["minimum"], 1)
        self.assertIsNone(count["exact"])

