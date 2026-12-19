"""Prepare an inspection workbook. Frozen facts and editable experiments occupy separate sheets."""
from fractions import Fraction
from hashlib import sha256
from importlib.resources import files
import json
from pathlib import Path
import subprocess
import tempfile

from .ab import runtime
from .brief import SYMBOLS, candidate_detail, tally
from .dependence import details as loss_details
from .io import dump, require
from .rules import OPS
from .money_view import money

MAX_ROWS = 2000


def _join(values, sep=", "):
    return sep.join(str(v) for v in values) or "—"


def _route(check, route):
    if "exact" in route:
        result = route["result"]
        text = route["exact"] + " " + route["unit"]
        if "display" in result:
            return text + "  /  expected " + result["display"] + "  /  reported " + str(result["reported"])
        test = check["provisions"][0]["test"]
        return text + " " + SYMBOLS[test["op"]] + " " + str(test["value"]) + "  /  asserted " + str(result["asserted"])
    if "rows" in route:
        return str(route["eligible_keys"]) + " eligible. " + ", ".join(
            str(n) + " " + s for s, n in route["counts"].items() if n)
    return route["reason"]


def _detail(entry):
    text = []
    for route in entry["routes"]:
        if "exact" in route:
            text.append(_route(entry, route))
        for row in route.get("rows", []):
            if row["verdict"] == "PASS" or len(text) >= 2:
                continue
            obs, cut = row["observations"], row["limits"]
            if row["verdict"] in ("PASS", "FAIL") and route["unit"] == "UTC_minute_of_day" and len(obs) == len(cut) == 1:
                obs, cut = [[_clock(v[0])] for v in (obs, cut)]
            text.append(_join(row["key"], " / ") + "   " + _join(obs) + " vs " + _join(cut))
    return "\n".join(text[:2]) or entry["reason"]


def _clock(value):
    try:
        raw = Fraction(value)
    except (ValueError, ZeroDivisionError):
        return str(value) or "missing"
    if raw.denominator != 1 or not 0 <= raw < 1440:
        return str(value)
    return "%02d:%02d UTC" % divmod(int(raw), 60)


def _swap(rows, op):
    """Find a single interchange that repairs all failed comparisons without changing totals."""
    failed = [i for i, row in enumerate(rows) if row[3] == "FAIL"]
    if len(failed) != 1 or len(rows) > 800:
        return None
    first = failed[0]
    _, value, limit, _ = rows[first]
    for j, (_, v, cut, _) in enumerate(rows):
        if first != j and OPS[op](v, limit) and OPS[op](value, cut):
            return [6 + first, v, 6 + j, value]
    return None


def _sample(checks):
    """Restrict editable trials to one complete, agreed, exact integer route."""
    for c in checks:
        if c["kind"] != "every" or c["verdict"] not in ("PASS", "FAIL") or len(c["routes"]) != 1:
            continue
        r = c["routes"][0]
        if not r.get("rows") or not r["execution"] or r["eligible_keys"] != len(r["rows"]):
            continue
        sample = []
        clock = r["unit"] == "UTC_minute_of_day"
        for m in r["rows"]:
            if (m["verdict"] not in ("PASS", "FAIL") or len(m["limits"]) != 1
                    or len(m["observations"]) != 1):
                break
            values = [Fraction(v[0]) for v in (m["observations"], m["limits"])]
            if any(x.denominator != 1 or abs(x) > 10**12 or (clock and not 0 <= x < 1440)
                   for x in values):
                break
            v, limit = map(int, values)
            sample.append([_join(m["key"], " / "), v, limit, m["verdict"]])
        else:
            return {"id": c["id"], "unit": r["unit"], "clock": clock, "op": SYMBOLS[r["op"]],
                    "rows": sample, "verdict": c["verdict"], "swap": _swap(sample, r["op"])}
    return None


def _visible(check):
    for r in check["routes"]:
        yield r["input"], None, r
        for i, alt in enumerate(r.get("alternatives", []), 1):
            yield r["input"] + " [" + str(i) + "]", alt["rule"], alt


def packet(out, record):
    """Generate a bounded view of the decision. Reject oversized reports without silent omissions."""
    sheets = []
    checks = out["checks"]
    count = sum(len(r.get("rows", [])) for q in checks for _, _, r in _visible(q))
    require(count <= MAX_ROWS, "Excel inspection is limited to 2,000 observations. Export without --xlsx")

    def add(name, title, hint, widths, rows, freeze=5):
        require(len(widths) >= 2 and all(len(v) == len(widths) for v in rows), "Invalid worksheet layout")
        if not rows:
            return
        sheets.append(dict(name=name, title=title, hint=hint, widths=widths, rows=rows, freeze=freeze))

    candidates = []
    criteria, details, units, members, provisions, screening = [], [], [], [], [], []
    for c in checks:
        criteria.append([c["id"], c["verdict"], c["question"], c["criterion"], _detail(c)])
        for rule in c["provisions"]:
            provisions.append([c["id"], str(rule["id"]) + " v" + str(rule["version"]), rule["reference"],
                               rule["from"] + " to " + rule["through"], rule["definition"],
                               rule["authority"], c.get("selection_basis", "See decision.json")])
        for step in c["screening"]:
            screening.append([c["id"], str(step.get("id", "?")) + " v" + str(step.get("version", "?")),
                              step.get("metric"), step.get("reference"), step.get("status"), step.get("finding")])
        for r in c["routes"]:
            details.append([c["id"], r["input"], r["verdict"], _join(r["sources"]),
                            _route(c, r), c["challenge"], _join(c["blocked_by"])])
            for i, alt in enumerate(r.get("alternatives", []), 1):
                rule = alt["rule"]
                candidates.append([c["id"], r["input"] + " [" + str(i) + "]",
                                   rule["id"] + " v" + rule["version"], rule["reference"],
                                   alt["verdict"], candidate_detail(alt), r["verdict"]])
        for source, rule, r in _visible(c):
            for name, facts in r.get("inputs", {}).items():
                units.append([c["id"], source, name, facts["exact"], facts["unit"],
                              _route({"provisions": [rule]} if rule else c, r), r["verdict"]])
            for row in r.get("rows", []):
                members.append([c["id"], source, _join(row["key"], " / "),
                                _join(row["observations"]), SYMBOLS[r["op"]], _join(row["limits"]),
                                "UTC minutes" if r["unit"] == "UTC_minute_of_day" else r["unit"], row["verdict"], _join(row["source_lines"]),
                                _join(row["roster_lines"]), row["reason"]])
    sample = _sample(checks)
    evidence = [[s["id"], s.get("file", "Not supplied"), s["status"], s["locator"], s["origin"], s["standing"],
                 _join(s.get("parents", [])), s["reason"]] for s in out["sources"]]
    requests = [[r["user"]["id"], r["user"]["text"], r["status"], r["finding"],
                 r["user"].get("relation"), _join(r["performed_on"]), r["reason"]] for r in out["user_checks"]]
    summary = [[out["boundary"], out["finding"], out["procedures"], out["mode"].title(), out["verdict"]]]
    add("Decision", "Verification result", "Claim under review   /   " + out["claim"], [190, 134, 256, 233, 308], summary, 6)
    if sample:
        add("Experiment", "Test one change", "", [254, 116, 108, 110, 125, 118, 127, 141],
            sample["rows"] and [r + [r[1], None, None, None] for r in sample["rows"]], 5)
    monetary = money(checks)
    if monetary:
        add("Recalculate", "Recompute the reported amount", "", [195, 165, 165, 104, 410],
            [[monetary["check"], None, None, monetary["unit"], monetary["reference"]]], 5)
    loss = out.get("sensitivity", {})
    cases = [[step["source"], _join(step["withheld"]), out["finding"], step["finding"],
              step["procedures"], loss_details(step)] for step in loss.get("rows", [])]
    pairs = loss.get("pairs", {})
    paired_rows = [[*step["sources"], *step["single_findings"], step["finding"],
                    "Yes" if step["finding_only_together"] else "No",
                    "Yes" if step["work_only_together"] else "No",
                    _join(step["withheld"]), loss_details(step)] for step in pairs.get("rows", [])]
    table = [
        ("Sensitivity", "Which records change the conclusion?", "One source and its copies withheld in memory per row. These scenarios cannot replace the original decision.",
         [122, 173, 155, 157, 128, 395],
         ["Source", "Withheld", "Finding now", "If unavailable", "Procedure", "Conditions and requests that change"], cases),
        ("Joint loss", "Which two records matter together?",
         "Each row withholds the two named records and dependent copies. Yes means that only losing both changes that outcome.",
         [125, 125, 126, 126, 121, 136, 136, 188, 366],
         ["Record A", "Record B", "Without A", "Without B", "Without both", "Finding only together",
          "Work only together", "All withheld", "Conditions and requests that change"], paired_rows),
        ("Routes", "Proof routes", "Each route needs all its listed sources. Independent alternatives and disagreements stay visible.",
         [112, 104, 112, 194, 226, 280, 130], ["Condition", "Input", "Result", "Sources", "Observation", "What could go wrong", "Blocked by"], details),
        ("Candidates", "What each provision implies", "Match the number in brackets to the candidate in review.txt. Resolve authority before using a conditional result.",
         [120, 115, 125, 197, 125, 327, 130], ["Condition", "Input [#]", "Version", "Reference", "If applied", "Observed test", "Route"], candidates),
        ("Members", "Individual comparisons", "Recorded results. Check the full key against both source files. Times are minutes from midnight UTC where indicated.",
         [90, 90, 238, 108, 66, 88, 149, 112, 87, 87, 190],
         ["Condition", "Input", "Member key", "Observed", "Test", "Limit", "Unit", "Result", "Input line", "Roster line", "Reason"], members),
        ("Amounts", "Calculation inputs", "Exact values include fractions. Check operations.csv and predicates.csv in R to reproduce the numerical test.",
         [140, 130, 158, 161, 102, 312, 119], ["Condition", "Input", "Operand", "Exact value", "Unit", "Result and test", "Finding"], units),
        ("Rules", "Applicable provisions", "Rule selection uses the recorded authority, scope and date. Resolve competing provisions before relying on the result.",
         [120, 110, 159, 155, 270, 182, 223], ["Condition", "Version", "Reference", "Period", "Definition", "Authority", "Selection"], provisions),
        ("Screening", "Rules considered", "Each row shows how a record in the register was treated for this condition.",
         [128, 126, 223, 254, 141, 302], ["Condition", "Version", "Metric", "Reference", "Status", "Disposition"], screening),
        ("Sources", "Evidence and origin", "A matching file digest confirms the recorded bytes. The reviewer must confirm origin and scope.",
         [95, 140, 109, 218, 168, 119, 120, 216],
         ["Source", "File", "Status", "Locator", "Origin", "Role", "Parents", "Reason"], evidence),
        ("Requests", "Original instructions", "The requested procedure and the conclusion on the evidence are assessed separately.",
         [80, 307, 123, 113, 135, 145, 256],
         ["Item", "Original wording", "Procedure", "Finding", "Relation", "Performed on", "Reason"], requests),
    ]
    for name, title, hint, widths, header, rows in table:
        if rows:
            add(name, title, hint, widths, [header, *rows])
    require(sum(len(s["rows"]) for s in sheets) <= 6000, "Split the Excel view or export without --xlsx")
    assert dump(out, pretty=True).encode("utf-8") + b"\n" == record
    basis = out["basis"]
    info = [["Scope", out["scope"] + "   /   " + out["period_from"] + " to " + out["as_of"]],
            ["Purpose", out["purpose"]], ["Population", out["population"]],
            ["Next action", out["next"]]]
    if loss:
        info.append(["Sensitivity", (str(len(loss["finding_changes"])) + " of " + str(loss["tested"]) +
                    " losses change the finding. " + loss["limit"]) if cases else "No available records to test."])
    if pairs:
        info.append(["Joint loss", "Pairs that matter only together · finding " + str(len(pairs["finding_only_together"])) +
                     " · requested work " + str(len(pairs["work_only_together"])) +
                     " · pairs tested " + str(pairs["tested"]) + ". Keep all actual evidence."])
    for check in out["checks"]:
        if tally(check):
            info.append(["Exception count", tally(check)])
    for card in out["evidence_cards"]:
        if "boundary" in card:
            info.append(["Decision boundary", card["boundary"] + "   /   " + _join(card["locations"])])
        elif card["verdict"] == "CONFLICT" and "member" in card:
            info.append(["Disputed member", card["text"] + "   /   " + _join(card["locations"])])
    if out["user_checks"]:
        label = "   /   " + out["comparison"] if out["mode"] == "compare" else ""
        info.append(["Requested checks", out["user_finding"] + label])
    if out["prior"]:
        info.append(["First plan SHA-256", out["prior"]["design_sha256"] + "   /   " + out["prior_anchor"]])
    for r in out["readings"]:
        info.append(["Interpretations", r["check"] + " " + r["original"] + "   /   " + r["item"] +
                     " " + r["requested"] + "   /   combined " + r["combined"]])
    if out["outside"]:
        info.append(["Outside scope", _join(out["outside"])])
    cost = out["retrieval"]
    if cost["sources"]:
        info.append(["Records to retrieve", _join(cost["sources"]) + "   /   " + str(cost["total"]) +
                     " minutes. " + cost["limit"]])
    if cost["unknown_costs"]:
        info.append(["Cost unknown", _join(cost["unknown_costs"]) + ". " + cost["limit"]])
    if cost["unpriced_questions"]:
        info.append(["Still open", _join(cost["unpriced_questions"])])
    info.extend([["Review basis", ("Confirmed by " if out["basis_confirmed"] else "Pending with ") +
                  basis["reviewer"] + "   /   " + basis["reference"]],
                 ["Omission check", basis["omission_test"]], ["Limits", out["limit"]],
                 ["Case SHA-256", out["case_sha256"]], ["Decision SHA-256", sha256(record).hexdigest()]])
    return {"sheets": sheets, "checks": criteria, "trial": sample, "money": monetary, "info": info,
            "label": out.get("illustration", "Reviewed case   /   Original result preserved in decision.json")}


def build(out, record, previews=None):
    from .inspect_export import validated
    data = packet(out, record)
    exe, root = runtime()
    script = files("fpr").joinpath("inspection_xlsx.mjs").read_bytes()
    with tempfile.TemporaryDirectory(prefix="fpr-check-") as tmp:
        staging = Path(tmp)
        source, raw = staging / "packet.json", staging / "review.xlsx"
        source.write_text(dump(data), encoding="utf-8")
        cmd = [str(exe), "--input-type=module", "-", str(source), str(raw), str(staging)]
        if previews is not None:
            cmd.append("preview")
        proc = subprocess.run(cmd, cwd=root, input=script, capture_output=True, shell=False, timeout=240)
        if proc.returncode:
            raise ValueError("Workbook export failed. " + proc.stderr.decode("utf8", "replace")[-800:])
        result = validated(raw, data, json.loads((staging / "layout.json").read_text(encoding="utf-8")))
        if previews is not None:
            folder = Path(previews)
            folder.mkdir(exist_ok=False, parents=True)
            for img in staging.glob("*.png"):
                (folder / img.name).write_bytes(img.read_bytes())
    return result
