"""Export safe, flat arithmetic inputs for a second implementation in base R."""
import csv
import io
from fractions import Fraction

from .compute import number
from .io import require


def _csv(rows):
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    for row in rows:
        # Free-form labels are prefixed with a fixed word before reaching a spreadsheet.
        for value in row:
            text = str(value).strip()
            if text.startswith(("=", "@", "+", "-")):
                Fraction(text)  # Only exact numeric fields may start with a sign.
        writer.writerow(row)
    return out.getvalue().encode("utf-8")


def readings(check):
    for r in check["routes"]:
        if r["execution"]:
            yield r["input"], "selected", check["provisions"][0], r
        for i, alt in enumerate(r.get("alternatives", []), 1):
            if alt["execution"]:
                yield r["input"], "candidate_" + str(i), alt["rule"], alt


def tables(out):
    nodes = [["check_id", "source_id", "reading", "node", "operation", "children", "literal", "reference"]]
    tests = [["check_id", "source_id", "reading", "root", "test", "threshold", "assertion", "places", "rounding",
              "python_value", "verdict"]]
    members = [["check_id", "source_id", "reading", "row", "member", "test", "value", "threshold", "verdict"]]
    for check in out["checks"]:
        for source, reading, rule, route in readings(check):
            prefix = [check["id"], source, reading]
            if "rows" in route:
                for i, r in enumerate(route["rows"], 1):
                    if r["verdict"] in ("PASS", "FAIL"):
                        members.append(prefix + [i, "Member " + " / ".join(r["key"]), route["op"],
                                                 str(number(r["observations"][0])), str(number(r["limits"][0])),
                                                 r["verdict"]])
                continue
            start = len(nodes)

            def record(expr):
                if isinstance(expr, str):
                    row = ["input", "", route["inputs"][expr]["exact"], "Input " + expr]
                else:
                    children = [str(record(arg)) for arg in expr["args"]]
                    row = [expr["op"], "|".join(children), "", ""]
                i = len(nodes) - start + 1
                nodes.append(prefix + [i, *row])
                return i

            root = record(rule["formula"])
            test = rule["test"]
            if test["op"] == "reported":
                cols = ["reported", "", str(number(route["result"]["reported"])),
                        test["places"], test["rounding"]]
            else:
                cols = [test["op"], str(number(test["value"])), str(int(route["result"]["asserted"])), "", ""]
            tests.append(prefix + [root, *cols, route["exact"], route["verdict"]])
    require(len(nodes) <= 500001 and len(members) <= 500001, "Split this large report before creating flat tables")
    return {"operations.csv": _csv(nodes), "predicates.csv": _csv(tests), "members.csv": _csv(members)}
