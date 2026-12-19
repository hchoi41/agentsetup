"""Independent late-member and evidence-gap controls."""
import csv
from io import StringIO
from unittest import TestCase

from .brief import brief
from .evidence import packaged
from .inspection import packet
from .io import dump
from .linked_tests import example, mutated
from .scope_tests import single


def stated(name):
    late = name in ("blank_peer", "unparsable_peer", "unreadable_day", "bad_limit", "wrong_units",
                    "wrong_count", "bad_key", "missing_peer")
    case = single("late" if late else "clean", "every")
    event = case["sources"]["carrier"]["file"]
    tables = {f: list(csv.reader(StringIO(packaged(f).decode()))) for f in (event, "roster.csv")}
    rows = tables[event]
    if name == "blank_peer":
        rows[4][-2] = ""
    elif name == "unparsable_peer":
        rows[4][-2] = "unreported"
    elif name == "unreadable_day":
        rows[4][3] = "2026-04-31"
    elif name == "bad_limit":
        tables["roster.csv"][4][-2] = ""
    elif name == "wrong_units":
        rows[4][-1] = "local"
    elif name == "outside_time":
        rows.append(list(rows[1]))
        rows[-1][3] = "2026-03-31"
    elif name == "exclusive_boundary":
        rows[1][-2] = "620"
    elif name == "wrong_count":
        rows[4].pop()
    elif name == "bad_key":
        rows[4][1] = ""
    elif name == "predate":
        rows[1][3] = "2026-03-31"
    elif name == "missing_peer":
        rows.pop()
    elif name == "duplicate_same":
        rows.append(rows[1])
    elif name == "bad_clock":
        rows[1][-2] = "1440"
    elif name == "only_blanks":
        for record in rows[1:]:
            record[-2] = ""
    elif name == "valid_tie":
        rows[1][-2] = "620"
        rows[4][-2] = ""
    elif name == "opposing_witness":
        rows.append(list(rows[1]))
        rows[-1][-2] = "620"
    else:
        raise ValueError("Unknown scenario")
    # These exercises explicitly authorize isolated cell issues and recorded date exclusions.
    reg = example("register")
    reg["rules"][1]["formula"]["scope_policy"] = "line_exceptions"
    data = {"register.json": dump(reg).encode()}
    for f, content in tables.items():
        out = StringIO(newline="")
        csv.writer(out, lineterminator="\n").writerows(content)
        data[f] = out.getvalue().encode()
    return mutated(case, data)


class IndividualExceptions(TestCase):
    def test_disproof_survives_an_unusable_peer(self):
        for name in ("blank_peer", "unparsable_peer", "unreadable_day", "bad_limit", "wrong_units",
                     "bad_key", "missing_peer", "valid_tie"):
            with self.subTest(name=name):
                r = stated(name)
                self.assertEqual((r["finding"], r["verdict"]), ("FAIL", "FAIL"))
                route = r["checks"][0]["routes"][0]
                self.assertGreaterEqual(route["counts"]["HOLD"], 1)
                self.assertEqual(route["counts"]["FAIL"], 1)
                self.assertIn("D-A / 47 / r3", brief(r))
                packet(r, (dump(r, pretty=True) + "\n").encode())

    def test_scope_exception_in_the_source(self):
        for name, state in (("outside_time", "PASS"), ("predate", "HOLD")):
            r = stated(name)
            self.assertEqual(r["verdict"], state)
            route = r["checks"][0]["routes"][0]
            self.assertEqual(route["out_of_period"][0]["line"], 6 if name == "outside_time" else 2)
            self.assertIn("Outside period", brief(r))

    def test_structural_and_cell_errors(self):
        r = stated("wrong_count")
        self.assertFalse(r["executed"])
        self.assertIn("line 5", r["next"])
        for name, state in (("exclusive_boundary", "FAIL"), ("wrong_count", "HOLD"), ("duplicate_same", "HOLD"),
                            ("bad_clock", "HOLD"), ("only_blanks", "HOLD"), ("opposing_witness", "CONFLICT")):
            self.assertEqual(stated(name)["verdict"], state)
        self.assertIn("line 5", brief(stated("blank_peer")))
