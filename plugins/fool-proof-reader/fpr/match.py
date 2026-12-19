"""Full outer comparison of one row per business key. No implicit aggregation."""
import csv
import io
import re
from collections import defaultdict
from decimal import Decimal, localcontext

from .io import require

AMOUNT = re.compile(r"[+-]?[0-9]{1,30}(?:\.[0-9]{1,12})?\Z")
FIELDS = {"id", "amount", "unit", "label"}


def _rows(text, side):
    raw = csv.reader(io.StringIO(text, newline=""), strict=True)
    cols = next(raw, [])
    allowed = FIELDS | ({"exclude_reason"} if side == "source" else set())
    require(len(set(cols)) == len(cols) and FIELDS <= set(cols) <= allowed,
            side + " needs exactly id, amount, unit, label. Only source accepts exclude_reason.")
    rows = defaultdict(list)
    for r in raw:
        n = raw.line_num
        require(len(r) == len(cols), f"{side} line {n} has the wrong column count")
        row = dict(zip(cols, r))
        key = row["id"]
        require(key and key == key.strip(), f"{side} line {n} needs an exact, nonblank id")
        require(all(s == s.strip() for s in r),
                f"{side} line {n} has outer whitespace. Resolve it explicitly.")
        value = row["amount"]
        require(not value or AMOUNT.fullmatch(value),
                f"{side} line {n} needs plain decimal text or a blank amount")
        row["line"] = n
        rows[key].append(row)
    return rows


def _totals(rows):
    # The accepted scale is bounded. Keep enough extra digits to add all rows exactly.
    values = defaultdict(Decimal)
    incomplete = []
    n = 0
    with localcontext() as ctx:
        ctx.prec = 44 + len(str(sum(map(len, rows.values()))))
        for group in rows.values():
            for row in group:
                if row.get("exclude_reason"):
                    continue
                n += 1
                if row["amount"] == "" or not row["unit"]:
                    incomplete.append(row["line"])
                else:
                    values[row["unit"]] += Decimal(row["amount"])
    return {"rows": n, "totals": None if incomplete else
            {k: format(v, "f") for k, v in sorted(values.items())}, "unknown_lines": incomplete}


def compare(source, report):
    """Assume exactly one labelled row per included source ID. Inputs are CSV text."""
    left, right = _rows(source, "source"), _rows(report, "report")
    findings, excluded, aligned = [], [], []

    def note(level, code, key):
        findings.append({"severity": level, "issue": code, "id": key,
                         "source_lines": [r["line"] for r in left.get(key, [])],
                         "report_lines": [r["line"] for r in right.get(key, [])]})

    if not left:
        note("HOLD", "empty_source", None)
    for key in sorted(left.keys() | right.keys()):
        source_rows, b = left.get(key, []), right.get(key, [])
        a = [r for r in source_rows if not r.get("exclude_reason")]
        excluded.extend({"id": key, "reason": r["exclude_reason"], "line": r["line"]}
                        for r in source_rows if r.get("exclude_reason"))
        start = len(findings)
        if len(source_rows) > 1:
            note("HOLD", "duplicate_source_key", key)
        if len(b) > 1:
            note("FAIL", "duplicate_report_key", key)
        if not source_rows:
            note("FAIL" if left else "HOLD", "unexpected_id", key)
        if source_rows and not a:
            if b:
                note("FAIL", "excluded_id_present", key)
        else:
            if a and not b:
                note("FAIL", "missing_id", key)
            for origin, group in (("source", a), ("report", b)):
                for col in ("label", "unit", "amount"):
                    if any(row[col] == "" for row in group):
                        level = "FAIL" if col == "label" and origin == "report" else "HOLD"
                        note(level, f"blank_{origin}_{col}", key)
            if len(a) == len(b) == 1:
                x, y = a[0], b[0]
                if x["label"] and y["label"] and x["label"] != y["label"]:
                    note("FAIL", "label_mismatch", key)
                if x["unit"] and y["unit"]:
                    if x["unit"] != y["unit"]:
                        note("FAIL", "unit_mismatch", key)
                    elif x["amount"] and y["amount"] and Decimal(x["amount"]) != Decimal(y["amount"]):
                        note("FAIL", "amount_mismatch", key)
        aligned.append({"id": key, "source": source_rows, "report": b,
                        "issues": [x["issue"] for x in findings[start:]]})
    if left and not any(not row.get("exclude_reason") for group in left.values() for row in group):
        note("HOLD", "no_included_source_rows", None)
    totals = {"source": _totals(left), "report": _totals(right)}
    equal = None
    x, y = (totals[side]["totals"] for side in ("source", "report"))
    if x is not None and y is not None:
        equal = {k: Decimal(v) for k, v in x.items()} == {k: Decimal(v) for k, v in y.items()}
    verdict = "FAIL" if any(x["severity"] == "FAIL" for x in findings) else "HOLD" if findings else "PASS"
    return {"verdict": verdict, "scope": "One included source row to one labelled report row per ID",
            "counts_and_amounts": totals, "totals_agree": equal, "excluded": excluded,
            "issues": findings, "alignment": aligned}
