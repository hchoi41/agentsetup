"""A concise operator report. User text is printed as data, never executed."""
from .io import dump
from .explain import clock
from .dependence import details as loss_details

SYMBOLS = {"lt": "<", "le": "<=", "gt": ">", "ge": ">=", "eq": "="}


def _line(value):
    return "".join(c if c.isprintable() else " " for c in str(value))


def candidate_detail(alt):
    """State what a disputed rule would imply without deciding which rule governs."""
    if not alt["execution"]:
        return alt["reason"]
    if "exact" in alt:
        result = alt["result"]
        text = alt["exact"] + " " + alt["unit"]
        if "reported" in result:
            return text + " · expected " + str(result["display"]) + " · reported " + str(result["reported"])
        test = alt["rule"]["test"]
        return text + " · test " + SYMBOLS[test["op"]] + " " + str(test["value"]) + " · asserted " + str(result["asserted"])
    counts = ", ".join(str(n) + " " + k for k, n in alt["counts"].items() if n)
    counts += " · required " + SYMBOLS[alt["op"]] + " limit"
    row = next((m for m in alt["rows"] if m["verdict"] != "PASS"), None)
    if row:
        show_time = row["verdict"] == "FAIL" and alt["unit"] == "UTC_minute_of_day"
        observations, limits = row["observations"], row["limits"]
        if show_time:
            observations, limits = [[clock(x) for x in values] for values in (observations, limits)]
        counts += " · " + " / ".join(row["key"]) + " · observed " + (", ".join(observations) or "missing")
        counts += " · limit " + (", ".join(limits) or "missing") + ("" if show_time else " " + alt["unit"])
    return counts or alt["reason"]


def tally(check):
    """Distinguish a finding from the population count it might appear to imply."""
    if check["kind"] != "every":
        return ""
    data = check.get("exception_count", {})
    title = check["id"] + " · violations on the declared roster"
    if data.get("exact") is not None:
        return title + " · " + str(data["exact"]) + " of " + str(data["eligible"]) + " eligible"
    if data.get("minimum"):
        return title + " · at least " + str(data["minimum"]) + " confirmed · total unresolved"
    return title + " · total unresolved"


def describe(check, card):
    lines = [check["id"] + "  " + check["verdict"] + "   " + check["question"]]
    if not card["locations"]:
        lines.append("   " + check["reason"])
    if tally(check):
        lines.append("   " + tally(check))
    for p in check["provisions"]:
        lines.append(f'   {p["id"]} v{p["version"]} · {p["reference"]} · {p["from"]} to {p["through"]}')
    for route in check["routes"]:
        head = "   " + route["input"] + " · " + route["verdict"] + " · "
        if "exact" in route:
            d = route["result"]
            fact = route["exact"] + " " + route["unit"]
            if "reported" in d:
                if card["locations"]:
                    fact = "Unrounded amount " + fact
                else:
                    fact += " · displayed " + str(d["reported"]) + " · expected " + str(d["display"])
            else:
                t = check["provisions"][0]["test"]
                fact += " · test " + SYMBOLS[t["op"]] + " " + str(t["value"]) + " · asserted " + str(d["asserted"])
            lines.append(head + fact)
        elif "rows" in route:
            counts = route["counts"]
            lines.append(head + str(route["eligible_keys"]) + " eligible keys · " +
                         ", ".join(str(n) + " " + k for k, n in counts.items() if n))
            for skip in route.get("out_of_period", [])[:3]:
                lines.append("     Outside period · " + skip["column"] + " line " + str(skip["line"]) +
                             " · " + " / ".join(skip["key"]))
            adverse = [r for r in route["rows"] if r["verdict"] != "PASS"]
            for r in adverse[:3]:
                if r["key"] == card.get("member") and route["unit"] == "UTC_minute_of_day" and "comparator" in card:
                    continue
                lines.append("     " + " / ".join(r["key"]) + " · " + r["reason"] + " · " +
                             (", ".join(r["observations"]) or "no value") + " against " +
                             (", ".join(r["limits"]) or "no limit") + " " + route["unit"])
            if len(adverse) > 3:
                lines.append("     See the structured result for " + str(len(adverse) - 3) + " additional exceptions")
        elif "alternatives" in route:
            lines.append(head + route["reason"])
            for i, alt in enumerate(route["alternatives"], 1):
                rule = alt["rule"]
                lines.append(f'     Candidate {i} · {rule["id"]} v{rule["version"]} · {alt["verdict"]} · ' +
                             candidate_detail(alt))
            readings = route["alternatives"]
            if len(readings) > 1 and all("exact" in v and v["execution"] for v in readings):
                values = {(v["exact"], v["unit"], v["result"].get("display"), v["verdict"]) for v in readings}
                if len(values) == 1:
                    lines.append("     Same conditional amount and result. Confirm the governing version separately.")
        elif route["unavailable"] or route["reason"] != "Awaiting the applicable check":
            lines.append(head + route["reason"].removeprefix(route["input"] + " · "))
    return lines


def brief(out):
    if "verdict" not in out:
        return dump(out, pretty=True) + "\n"
    if "checks" not in out:
        return "HOLD · " + out["reason"] + "\n" + out["limit"] + "\n"
    rows = [out["headline"], "Claim under review   " + out["claim"], out["scope"] + " · " + out["period_from"] + " to " + out["as_of"],
            out["purpose"] + " · " + out["population"],
            "Finding " + out["finding"] + "   |   Requested procedures " + out["procedures"],
            "Next   " + out["next"]]
    if out.get("illustration"):
        rows.insert(0, out["illustration"])
    for q, card in zip(out["checks"], out["evidence_cards"]):
        rows += ["", *describe(q, card)]
        if card["locations"]:
            rows.append("   " + card["text"])
            if card.get("boundary"):
                rows.append("   " + card["boundary"])
            rows.append("   See " + "   /   ".join(card["locations"]))
    if out["user_checks"]:
        rows += ["", "Requested checks · " + out["user_finding"]]
        if out["mode"] == "compare":
            rows.append(out["comparison"])
            if out["prior"]:
                rows.append("Recorded plan SHA-256   " + out["prior"]["design_sha256"] +
                            " · separate check " + out["prior_anchor"])
        for a in out["user_checks"]:
            u = a["user"]
            rows.append(u["id"] + " · " + a["status"] + " · " + u["text"])
            rows.append("   " + a["reason"])
    for reading in out["readings"]:
        rows.append("Readings for " + reading["check"] + "   " + reading["original"] +
                    "   |   " + reading["item"] + "   " + reading["requested"] +
                    "   |   Combined   " + reading["combined"])
    if out["outside"]:
        rows += ["", "Outside the requested scope", *out["outside"]]
    for proof in out["independence_relied_on"]:
        rows.append("Independence of " + " and ".join(proof["sources"]) + " relies on " + proof["reference"])
    for pair in out["independence_questions"]:
        rows.append("Verify separate original measurements for " + " and ".join(pair))
    choice = out["retrieval"]
    if choice["sources"]:
        rows += ["", "Retrieval plan · " + str(choice["total"]) + " minutes for the listed sources",
                 *["   " + s for s in choice["sources"]], choice["limit"]]
    if choice["unknown_costs"]:
        rows += ["", choice["limit"]]
        for row in choice["combinations"][:5]:
            cost = row["minutes"]
            rows.append("   " + ", ".join(row["sources"]) +
                        (" · " + str(cost) + " minutes" if cost is not None else " · cost unknown"))
        for estimate in choice["estimates"]:
            rows.append("   Bundle   " + ", ".join(estimate["sources"]) + "   " + str(estimate["minutes"]) + " minutes")
        if choice["truncated"] or len(choice["combinations"]) > 5:
            rows.append("   See the structured record for up to 64 candidate combinations")
    if choice["unpriced_questions"]:
        rows.append("Unpriced checks · " + ", ".join(choice["unpriced_questions"]))
    if "sensitivity" in out:
        analysis = out["sensitivity"]
        rows += ["", "Evidence sensitivity · " + str(analysis["tested"]) + " records tested",
                 "Finding changes without   " + (", ".join(analysis["finding_changes"]) or "none"),
                 "Requested work changes without   " + (", ".join(analysis["work_changes"]) or "none"),
                 analysis["limit"]]
        for step in analysis["rows"]:
            rows.append("   Without " + ", ".join(step["withheld"]) + "   /   finding " +
                        step["finding"] + "   /   " + loss_details(step))
        if "pairs" in analysis:
            block = analysis["pairs"]
            rows += ["", "Joint loss · " + str(block["tested"]) + " pairs tested"]
            for field, title in [("finding", "Finding"), ("work", "Requested work")]:
                unique = block[field + "_only_together"]
                rows.append(title + " changes only when both records are unavailable · " + str(len(unique)))
            for test in block["rows"]:
                if test["finding_only_together"] or test["work_only_together"]:
                    rows.append("   Without " + " + ".join(test["sources"]) + "   /   finding " +
                                test["finding"] + "   /   " + loss_details(test))
            rows.append(block["limit"])
    if not out["basis_confirmed"]:
        rows.append("Pending   Confirm scope, evidence independence and list mappings with the responsible reviewer")
    rows += ["",out["limit"],"Case SHA-256   " + out["case_sha256"]]
    return "\n".join(_line(r) for r in rows) + "\n"
