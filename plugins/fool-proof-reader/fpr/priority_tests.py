"""Additional period, evidence and rule-priority cases."""
from copy import deepcopy
from unittest import TestCase

from .linked_tests import example, mutated, packaged
from .scope_tests import single, procedure, attest, competing, omit
from .io import dump


def date_case(name):
    case = single(kind="every")
    reg, data = example("register"), {}
    column = "day" if name == "literal_day" else "ship_date" if name in (
        "unmapped_date", "authorized_day", "mapped_outside") else "date"
    formula = reg["rules"][1]["formula"]
    formula["keys"][-1] = column
    if name in ("authorized_day", "mapped_outside"):
        formula["date_key"] = column
    for path in ("certified.csv", "roster.csv"):
        body = packaged(path).replace(b",date,", b"," + column.encode() + b",")
        if name in ("mapped_outside", "dated_outside"):
            body = body.replace(b"2026-05-02", b"2025-02-03")
        data[path] = body
    if name == "wrong_coverage":
        case["sources"]["roster"]["coverage"].update(period_from="2026-01-01", as_of="2026-03-31")
    data["register.json"] = dump(reg).encode()
    return mutated(case, data)


def priority(name):
    if name in ("literal_date", "unmapped_date", "literal_day", "authorized_day",
                "dated_outside", "mapped_outside", "wrong_coverage"):
        return date_case(name)
    if name in ("under_confirmed", "true_failure", "split_failure"):
        case = single(kind="every")
        second = dict(case["sources"]["carrier"], file="other.csv", origin="Independent depot office")
        case["sources"]["independent"] = second
        case["checks"][0].update(inputs=["carrier", "independent"], confirmations=2)
        data = {"certified.csv": packaged("depot.csv")}
        if name == "under_confirmed":
            omit(second)
        elif name == "true_failure":
            attest(case, "carrier", "independent")
            data["other.csv"] = data["certified.csv"]
        else:
            data["other.csv"] = packaged("certified.csv").replace(b",659,", b",660,")
        return mutated(case, data)
    case = single()
    if name in ("price_gap", "pending_procedure"):
        a = case["sources"]["sales"]
        b = dict(a, origin="Local office", locator="Itemized accounting ledger")
        case["sources"]["other"] = b
        case["checks"][0]["inputs"].append("other")
        omit(b)
        b["cost"] = None
        if name == "price_gap":
            omit(a)
            a["cost"] = 3
        else:
            procedure(case, "other", "Also compare the fee against the separate operations ledger.")
        return mutated(case)
    reg = competing()
    net, gross = reg["rules"][0], reg["rules"][-1]
    if name in ("tags", "same_terms"):
        case["user"] = [{"id": "U1", "text": "Complete the required formal version selection."}]
        active = gross if name == "tags" else net
        second = deepcopy(active)
        second["version"] = "4"
        if name == "tags":
            second["context_only"]["returns"] = "For information only. Before-returns definition."
        reg["rules"] = [active, second]
    elif name == "incomplete":
        del net["test"]["rounding"]
        reg["rules"] = [net]
    elif name == "missing_terms":
        del gross["formula"]
        omit(case["sources"]["sales"])
    elif name == "missing_input":
        omit(case["sources"]["sales"])
        procedure(case, "sales", "Calculate this under each eligible provision on the ledger.")
    elif name == "multiple_overlap":
        third = deepcopy(net)
        third["id"] = "R3"
        del third["formula"]
        reg["rules"].append(third)
    else:
        raise ValueError("Unknown exercise")
    return mutated(case, {"register.json": dump(reg).encode()})


class PriorityTests(TestCase):
    def test_calendar_field_mapping(self):
        for n in ("literal_date", "authorized_day"):
            self.assertEqual(priority(n)["verdict"], "PASS")
        for n in ("unmapped_date", "literal_day", "dated_outside", "mapped_outside", "wrong_coverage"):
            r = priority(n)
            self.assertEqual(r["verdict"], "HOLD")
            self.assertFalse(r["executed"])

    def test_confirm_the_same_member(self):
        self.assertEqual(priority("under_confirmed")["verdict"], "HOLD")
        self.assertEqual(priority("true_failure")["verdict"], "FAIL")
        self.assertEqual(priority("split_failure")["verdict"], "CONFLICT")

    def test_approval_needs_precedence(self):
        for n in ("tags", "same_terms", "incomplete", "missing_terms"):
            result = priority(n)
            self.assertEqual(result["verdict"], "HOLD")
        for n in ("multiple_overlap", "missing_input"):
            self.assertEqual(priority(n)["verdict"], "CONFLICT")

    def test_unknown_price_and_pending_procedure(self):
        choice = priority("price_gap")["retrieval"]
        self.assertFalse(choice["optimal"])
        self.assertEqual(choice["unknown_costs"], ["other"])
        self.assertEqual([x["minutes"] for x in choice["combinations"] if x["minutes"] is not None], [3])
        r = priority("pending_procedure")
        self.assertEqual((r["finding"], r["procedures"], r["verdict"]), ("PASS", "OPEN", "HOLD"))
