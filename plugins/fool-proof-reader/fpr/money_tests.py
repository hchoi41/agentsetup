"""Exercise the conditions for offering an editable Excel replay."""
import io
from unittest import TestCase
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .case_cli import evaluate_case
from .inspection import build, packet
from .inspection_tests import record
from .io import dump
from .linked_tests import example, mutated, packaged
from .money_view import money
from .scope_tests import scenario, single
from .workbook_check import NS


def billed(amount, published):
    return mutated(single(), {"ledger.csv": packaged("ledger.csv").replace(b"120000", amount.encode()),
                              "claim.csv": packaged("claim.csv").replace(b"2000.00", published.encode())})


class MoneyView(TestCase):
    def test_admissible_amounts_and_ties(self):
        for amount, report, due, state in (("120000.24", "2000.00", 2000, "PASS"),
                                            ("120000.25", "2000.00", 2000.01, "FAIL"),
                                            ("120000.25", "2000.01", 2000.01, "PASS"),
                                            ("-80000.25", "-2000.00", -2000.01, "FAIL"),
                                            ("-80000.25", "-2000.01", -2000.01, "PASS"),
                                            ("20000", "0.00", 0, "PASS")):
            r = billed(amount, report)
            decision = money(r["checks"])
            self.assertEqual(decision["payable"], due)
            self.assertEqual(decision["result"], state)
        self.assertEqual(money(evaluate_case("@late")["checks"])["tie"], "120,000.25")

    def test_only_offer_the_supported_rule(self):
        for name in ("conditional", "inactive_purpose", "unknown_cost", "quarter", "same_denial", "every"):
            self.assertIsNone(money(scenario(name)["checks"]))
        self.assertIsNone(money(billed("100000000.01", "2000.00")["checks"]))
        self.assertIsNone(money(billed("120000.001", "2000.00")["checks"]))
        for patch in ({"rounding": "half_even"}, {"places": 1}):
            reg = example("register")
            reg["rules"][0]["test"].update(patch)
            o = mutated(single(), {"register.json": dump(reg).encode()})
            self.assertIsNone(money(o["checks"]))

    def test_reversed_order_of_factors(self):
        reg = example("register")
        reg["rules"][0]["formula"]["args"].reverse()
        o = mutated(single(), {"register.json": dump(reg).encode()})
        self.assertEqual(money(o["checks"])["payable"], 2000)


class ExcelMoney(TestCase):
    def test_signed_rounding_in_actual_saved_xlsx(self):
        result = billed("-80000.25", "-2000.00")
        data = packet(result, record(result))
        with ZipFile(io.BytesIO(build(result, record(result)))) as archive:
            names = [s["name"] for s in data["sheets"]]
            idx = names.index("Recalculate") + 1
            root = ET.fromstring(archive.read("xl/worksheets/sheet" + str(idx) + ".xml"))
            cells = {c.get("r"): c.findtext(NS + "v") for c in root.iter(NS + "c")}
            self.assertEqual(cells["D16"], "FAIL")
            self.assertEqual(float(cells["D14"]), -2000.01)
            self.assertEqual(float(cells["D15"]), 0.01)
            self.assertEqual(cells["C16"], cells["D16"])
            self.assertEqual(float(cells["C13"]), -2000.005)
