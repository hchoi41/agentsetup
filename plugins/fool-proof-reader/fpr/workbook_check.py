"""Independently check the exported workbook bytes against the validated input."""
import io
import math
from collections import Counter
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .compute import digest
from .io import require

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
LABELS = ("Same", "Different", "Unknown", "Review", "N/A")


def outcome(m):
    pair = m["a"], m["b"]
    if "Unknown" in pair:
        return "Unknown"
    if m["basis"] == "Review":
        return "Review"
    if "N/A" in pair:
        return "N/A"
    return "Same" if pair[0] == pair[1] else "Different"


def gap(m):
    return (Fraction(str(m["b"])) - Fraction(str(m["a"]))) * (100 if m["kind"] == "rate" else 1)


def close_gap(actual, exact):
    """Allow a few representable steps in the gap, never a tolerance based on large inputs."""
    if exact.denominator == 1:
        return actual == exact
    return (actual * exact > 0 and
            abs(actual - exact) <= 4 * Fraction.from_float(math.ulp(float(exact))))


def precision_fix(m):
    """Protect against cancellation when subtracting nearly identical Excel inputs."""
    if m["kind"] == "text" or outcome(m) not in ("Same", "Different"):
        return None
    x, y = m["a"], m["b"]
    direct = (float(y) - float(x)) * (100 if m["kind"] == "rate" else 1)
    expected = gap(m)
    why = f"Rescale {m['id']} or verify the full precision in Python. Excel cannot preserve this gap"
    with localcontext() as ctx:
        ctx.prec = 650  # Full span of the permitted input exponents and 15 significant digits.
        exact_decimal = Decimal(expected.numerator) / Decimal(expected.denominator)
        significant = "".join(map(str, exact_decimal.as_tuple().digits)).rstrip("0")
        require(len(significant) <= 15, why)
    if close_gap(Fraction.from_float(direct), expected):
        return None
    scale = max(0, -Decimal(str(x)).as_tuple().exponent, -Decimal(str(y)).as_tuple().exponent)
    places = max(0, scale - (2 if m["kind"] == "rate" else 0))
    require(scale <= 15 and close_gap(Fraction.from_float(round(direct, places)), expected), why)
    return scale


def _result_formula(r, kind):
    test = "ISTEXT" if kind == "text" else "ISNUMBER"
    same = f'EXACT("t"&C{r},"t"&D{r})' if kind == "text" else f'SIGN(D{r}-C{r})=0'
    return (f'IF(OR(C{r}="Unknown",D{r}="Unknown",LEN(TRIM(C{r}&""))=0,LEN(TRIM(D{r}&""))=0),'
            f'"Unknown",IF(NOT(AND(H{r}="Aligned",LEN(TRIM(J{r}))>0,LEN(TRIM(K{r}))>0)),'
            f'"Review",IF(OR(C{r}="N/A",D{r}="N/A"),IF(LEN(TRIM(L{r}))>0,"N/A","Review"),'
            f'IF(NOT(AND({test}(C{r}),{test}(D{r}))),"Review",IF({same},"Same","Different")))))')


def _gap_formula(row):
    r, m = row["r"], row["item"]
    rate = m["kind"] == "rate"
    delta = f"(D{r}-C{r})" + ("*100" if rate else "")
    if "scale" in row:
        n = row["scale"]
        places = max(0, n - (2 if rate else 0))
        delta = (f"IF(AND(C{r}=ROUND(C{r},{n}),D{r}=ROUND(D{r},{n})),"
                 f"ROUND({delta},{places}),{delta})")
    return f'IF(OR(F{r}="Same",F{r}="Different"),{delta},"")'


def verify_export(binary, spec):
    """Reject missing or stale caches, changed formulas, inputs, labels and index rows."""
    with ZipFile(io.BytesIO(binary)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and z.testzip() is None, "Invalid workbook container")
        require(not any("externalLinks" in k or "vbaProject" in k for k in names), "Unexpected link or macro")
        workbook = ET.fromstring(z.read("xl/workbook.xml"))
        sheets = list(workbook.iter(NS + "sheet"))
        require([s.get("name") for s in sheets] == ["Compare", "Metric index"]
                and all(s.get("state", "visible") == "visible" for s in sheets), "Unexpected workbook sheets")
        rel = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
        rels = {q.get("Id"):q.get("Target") for q in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        for i, sheet in enumerate(sheets, 1):
            require(rels.get(sheet.get(rel)) in (f"/xl/worksheets/sheet{i}.xml", f"worksheets/sheet{i}.xml"),
                    "Unexpected worksheet mapping")
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = ["".join(el.itertext()) for el in ET.fromstring(z.read("xl/sharedStrings.xml"))]

        def cells(i):
            root = ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml"))
            result = {}
            rows = list(root.iter(NS + "row"))
            require(all(x.get("hidden", "0") in ("0", "false") for x in rows), "Unexpected hidden row")
            require(len({x.get("r") for x in rows}) == len(rows), "Duplicate workbook row")
            if i == 1:
                levels = {x.get("r"):x.get("outlineLevel", "0") for x in rows}
                for item in spec["rows"]:
                    require(levels.get(str(item["r"])) == str(item["level"]), "Unexpected group depth")
            else:
                links = [(x.get("ref"),x.get("location")) for x in root.iter(NS + "hyperlink")]
                targets = [x["r"] for x in spec["rows"] if "item" in x]
                expected = [(f"A{j}", f"'Compare'!A{row}")
                            for j, row in enumerate(targets, spec["indexHeader"] + 1)]
                require(links == expected, "Index links do not match the metric rows")
            for c in root.iter(NS + "c"):
                addr, kind = c.get("r"), c.get("t", "n")
                require(addr and addr not in result and kind in ("s", "str", "inlineStr", "n")
                        and len(c.findall(NS + "v")) <= 1 and len(c.findall(NS + "f")) <= 1,
                        f"Bad cell on sheet {i} at {addr}")
                value = c.findtext(NS + "v")
                if kind == "s":
                    require(value and value.isdigit() and int(value) < len(shared), "Bad shared string")
                    value = shared[int(value)]
                elif kind == "inlineStr":
                    value = "".join(c.find(NS + "is").itertext())
                elif kind == "n" and value:
                    try:
                        d = Decimal(value)
                        require(d.is_finite() and -330 <= d.adjusted() <= 308, f"Bad number at {addr}")
                        value = Fraction(d)
                    except InvalidOperation as exc:
                        raise ValueError(f"Invalid number at {addr}") from exc
                result[addr] = (value if value != "" else None, c.findtext(NS + "f"))
            return result

        view, index = cells(1), cells(2)

    def check(addr, expected, formula=None, *, sheet=view, is_gap=False):
        value, expr = sheet.pop(addr, (None, None))
        label = ("Compare!" if sheet is view else "Metric index!") + addr
        require(expr == formula, f"Unexpected formula at {label}")
        if type(expected) in (float, int):
            expected = Fraction(str(expected))
        correct = (isinstance(value, Fraction) and close_gap(value, expected)
                   if is_gap else value == expected)
        require(correct, f"Stored value does not reconcile at {label}")

    top = spec["header"]
    check("C"+str(top), "A · " + spec["a"])
    check("D"+str(top), "B · " + spec["b"])
    check("A2", "A and B comparison")
    check("A3", spec["question"])
    check("A4", spec["scope"])
    for col, name in zip("ABCDEFG", ("All metrics", "Compared", *LABELS)):
        check(col + "5", name)
    check("A7", "Use the outline to collapse groups. Edit blue values and their sources. "
          "Differences are B minus A. Rate gaps use percentage points (pp).")
    for col, name in zip("ABEFGHJKL", ("Metric", "Unit", "B − A", "Result", "ID", "Basis",
                                        "A evidence", "B evidence", "Explanation")):
        check(f"{col}{top}", name)
    check("A2", "Metric index", sheet=index)
    check("A3", "Filter the group levels to find a metric. Select its ID to open the comparison row.", sheet=index)
    check("A4", spec.get("coverage", "The metric follows the last applicable group. Shorter paths have blank levels."),
          sheet=index)
    for col, title in zip("ABCDEFGHI", ("ID", "Metric", "Definition", "Level 1", "Level 2",
                                         "Level 3", "Level 4", "Level 5", "Type")):
        check(f"{col}{spec['indexHeader']}", title, sheet=index)
    by_row, counts = {}, Counter()
    n, gaps, groups = spec["indexHeader"], 0, 0
    for row in spec["rows"]:
        if "item" not in row:
            continue
        r, m = row["r"], row["item"]
        n += 1
        status = outcome(m)
        by_row[r] = status
        counts[status] += 1
        for letter, key in zip("ABCDGHJKL", ("metric", "unit", "a", "b", "id", "basis",
                                              "source_a", "source_b", "note")):
            check(f"{letter}{r}", m.get(key))
        path = m["groups"]
        info = [m["id"], m["metric"], m["definition"], *path, *([None] * (5-len(path))), m["kind"]]
        for letter, val in zip("ABCDEFGHI", info):
            check(f"{letter}{n}", val, sheet=index)
        check(f"F{r}", status, _result_formula(r, m["kind"]))
        numeric = m["kind"] != "text"
        has_gap = numeric and status in ("Same", "Different")
        check(f"E{r}", gap(m) if has_gap else None,
              _gap_formula(row) if numeric else None, is_gap=has_gap)
        gaps += int(has_gap)

    def count(start, end, label):
        return f'COUNTIFS(F{start}:F{end},"{label}")'

    for row in spec["rows"]:
        if "group" not in row:
            continue
        groups += 1
        r, end = row["r"], row["end"]
        start = r + 1
        check(f"A{r}", "   " * row["level"] + f"L{row['level']+1}    " + row["group"])
        nested = Counter(by_row[i] for i in range(start, end + 1) if i in by_row)
        check(f"C{r}", f"Metrics   {sum(nested.values())}", f'"Metrics   "&COUNTA(G{start}:G{end})')
        check(f"D{r}", f"Different   {nested['Different']}", '"Different   "&' + count(start, end, "Different"))
        check(f"E{r}", f"Open   {nested['Unknown'] + nested['Review']}",
              '"Open   "&(' + count(start, end, "Unknown") + "+" + count(start, end, "Review") + ")")
    last = top + len(spec["rows"])
    check("A6", spec["count"], f"COUNTA(G{top+1}:G{last})")
    check("B6", counts["Same"] + counts["Different"], "SUM(C6:D6)")
    for col, status in zip("CDEFG", LABELS):
        check(col + "6", counts[status], count(top+1, last, status))
    # Formula ranges also span heading rows. A stray status or ID can change recalculation.
    for label, leftover in (("Compare", view), ("Metric index", index)):
        for addr, (value, expression) in leftover.items():
            require(value is None and expression is None, f"Unexpected populated cell at {label}!{addr}")
    return {"verdict": "PASS", "sha256": digest(binary), "statuses": len(by_row),
            "numeric_gaps": gaps, "group_summaries": groups, "summary_cells": 7,
            "precision_guards": sum("scale" in row for row in spec["rows"]),
            "scope": "Supplied pairs, formulas and stored results at export. Source evidence requires review."}
