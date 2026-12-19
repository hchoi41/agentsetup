"""Short decision evidence, composed from the exact tests that actually ran."""
from fractions import Fraction

from .compute import number

LABELS = {"lt": "before", "le": "at or before", "gt": "after", "ge": "at or after", "eq": "at"}


def clock(value):
    """For already validated whole UTC minutes only."""
    minute = int(number(value))
    return "%02d:%02d UTC" % divmod(minute, 60)


def _location(row, lines):
    return row.get("file", row["id"]) + " line " + ", ".join(map(str, lines))


def _violation(row, route, records):
    """A decision boundary in the same unit. Never suggest modifying an actual observation."""
    val, lim = row["observations"][0], row["limits"][0]
    op = route["op"]
    label = " / ".join(row["key"])
    roster = next(records[k] for k in route["sources"] if records[k]["kind"] == "roster")
    trace = [_location(records[route["input"]], row["source_lines"]),
             _location(roster, row["roster_lines"])]
    data = dict(member=row["key"], locations=trace, observation=val, limit=lim, comparator=op)
    if route["unit"] == "UTC_minute_of_day":
        a, b = int(number(val)), int(number(lim))
        limit = b + {"lt": -1, "gt": 1}.get(op, 0)
        delta = f"Observed {clock(val)}, required {LABELS[op]} {clock(lim)}"
        if 0 <= limit < 1440:
            data.update(nearest_passing_minute=limit, distance_minutes=abs(a-limit))
            data["boundary"] = ("Nearest qualifying minute " + clock(str(limit)) +
                                " · distance " + str(data["distance_minutes"]) + " min")
        else:
            data["boundary"] = "No minute on that date can satisfy this test"
    else:
        op = {"lt": "<", "gt": ">", "le": "<=", "ge": ">=", "eq": "="}[op]
        delta = f"Observed {val}, required {op} {lim} {route['unit']}"
    return dict(data, text=label + " · " + delta)


def explain(check, records):
    """Show one decisive member per condition and the first usable numerical comparison."""
    state, name = check["verdict"], check["id"]
    card = {"check": name, "verdict": state, "text": check["reason"], "locations": []}
    if check.get("confirmed_counterexamples"):
        key = check["confirmed_counterexamples"][0]
        count = 0
        for route in check["routes"]:
            item = next((r for r in route.get("rows", []) if r["key"] == key and r["verdict"] == "FAIL"), None)
            if item:
                count += 1
                if count == 1:
                    card.update(_violation(item, route, records))
                else:
                    card["locations"].append(_location(records[route["input"]], item["source_lines"]))
        card["records_showing_violation"] = count
    elif check.get("disputed_keys"):
        key = check["disputed_keys"][0]
        card.update(member=key, text="Valid observations disagree for " + " / ".join(key))
        for route in check["routes"]:
            # The dispute is already established. Show even logs with only rejected lines for this member.
            row = next((r for r in route.get("rows", []) if r["key"] == key and r.get("measurements")), None)
            if row:
                source = records[route["input"]]
                for reading in row["measurements"]:
                    point = _location(source, [reading["line"]]) + " · " + reading["state"]
                    if "reason" in reading:
                        point += " · " + reading["reason"]
                    card["locations"].append(point)
        card["text"] += ". Each label describes one line. Reconcile the member before counting it"
    elif check["kind"] == "number" and state in ("PASS", "FAIL"):
        r = next((r for r in check["routes"] if r["execution"] and r["verdict"] == state), None)
        if r is not None and "reported" in r["result"]:
            result = r["result"]
            gap = Fraction(result["reported_minus_display"])
            delta = "agree" if not gap else "differ by " + str(abs(gap)) + " " + r["unit"]
            card.update(text="Reported " + result["reported"] + " · expected " + result["display"] +
                        " " + r["unit"] + " · figures " + delta, difference=str(gap))
            card["locations"] = [records[k]["file"] + " · " + records[k]["locator"]
                                  for k in r["sources"] if records[k]["kind"] in ("ledger", "report")]
    elif check.get("authority_conflict"):
        card.update(text="Resolve precedence before relying on either calculation",
                    locations=[p["id"] + " v" + p["version"] + " · " + p["reference"] for p in check["provisions"]])
    return card
