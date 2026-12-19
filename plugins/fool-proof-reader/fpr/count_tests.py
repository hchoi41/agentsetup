"""One late delivery disproves a universal assertion. A total needs full coverage."""
from copy import deepcopy
from unittest import TestCase

from .brief import brief
from .evidence import packaged
from .linked_tests import mutated
from .scope_tests import attest, omit, single


def count_case(name):
    case = single(kind="every")
    rule = case["checks"][0]
    head, *entries = packaged("certified.csv").decode("utf-8-sig").splitlines()
    def log(pattern):
        rows = [head]
        for row, symbol in zip(entries, pattern):
            cells = row.split(",")
            if symbol == "-":
                continue
            if symbol == "x":
                cells[-2] = str(int(cells[-2]) + 3)
            if symbol == "=":
                cells[-2] = str(int(cells[-2]) + 1)
            rows.append(",".join(cells))
        return ("\n".join(rows) + "\n").encode()

    patterns = {
        "all_ok": "oooo", "equal": "=ooo", "late_pair": "oxxo", "all_late": "xxxx",
        "two_gaps": "xo--", "early_gap": "ooo-", "no_events": "----",
        "independent_late": "xooo", "shared_late": "xooo", "shared_ok": "oooo",
        "conflict": "oooo", "mixed": "oxoo", "conflict_partial": "oooo",
        "one_missing": "xooo", "complement": "xo--", "alternate": "oooo",
        "duplicate": "oooo", "missing_roster": "oooo", "missing_rule": "oooo", "missing_all": "oooo",
    }
    more = {"independent_late": "xooo", "shared_late": "xooo", "shared_ok": "oooo",
            "conflict": "xooo", "mixed": "xxoo", "conflict_partial": "x---",
            "one_missing": None, "complement": "--oo", "alternate": "o---"}
    values = {"certified.csv": log(patterns[name])}
    if name == "duplicate":
        values["certified.csv"] += (entries[0] + "\n").encode()
    if name in more:
        rule["inputs"].append("B")
        b = deepcopy(case["sources"]["carrier"])
        b.update(file="other.csv", origin="Depot original", locator="Depot log")
        case["sources"]["B"] = b
        if more[name]:
            values["other.csv"] = log(more[name])
        else:
            omit(b)
        if name in ("independent_late", "shared_late", "shared_ok", "one_missing"):
            rule["confirmations"] = 2
            if name == "independent_late":
                attest(case, "carrier", "B")
            if name.startswith("shared_"):
                b.update(standing="copy", parents=["carrier"])
    if name.startswith("missing_"):
        omit(case["sources"][{"missing_roster": "roster", "missing_rule": "terms", "missing_all": "carrier"}[name]])
    return mutated(case, values)


class ExceptionCounts(TestCase):
    def test_never_turn_incomplete_coverage_into_a_zero(self):
        for key in ("early_gap", "no_events", "shared_ok", "conflict", "one_missing", "missing_rule", "missing_roster"):
            result = count_case(key)
            self.assertIn("total unresolved", brief(result), key)
            self.assertNotIn("0 of 4 eligible", brief(result))

    def test_minimum_count(self):
        for key in ("two_gaps", "mixed", "complement"):
            result = count_case(key)
            self.assertEqual(result["finding"], "FAIL")
            self.assertIn("at least 1 confirmed", brief(result))

    def test_distinct_count(self):
        for key, n in (("late_pair", 2), ("independent_late", 1), ("alternate", 0), ("all_late", 4)):
            result = count_case(key)
            self.assertIn(str(n) + " of 4 eligible", brief(result))
