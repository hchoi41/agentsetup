"""Test a universal claim on an explicitly keyed population and its observations."""
import csv
import io
import re
from collections import defaultdict
from datetime import date

from .compute import number
from .io import field, require, valid_keys
from .rules import OPS


def validate(rule, unit):
    """Only the exact key and per-member threshold comparator are supported."""
    require(rule.get("exceptions") == [] and rule.get("exclude") == {}
            and rule.get("constants", {}) == {} and rule.get("context_only", {}) == {}, "Resolve exceptions, exclusions and constants")
    require(rule.get("units") == {"limit": unit, "value": unit}, "Confirm the limit and observation units")
    formula, test = rule.get("formula"), rule.get("test")
    valid_keys(formula, ["op", "keys"], ["scope_policy", "date_key"])
    require(formula.get("scope_policy", "strict") in ("strict", "line_exceptions"),
            "Confirm whether the provision permits individual exceptions for units and dates")
    valid_keys(test, ["op"])
    keys = formula["keys"]
    require(formula["op"] == "per_member" and isinstance(keys, list) and 1 <= len(keys) <= 5
            and all(type(k) is str and re.fullmatch(r"[a-z][a-z0-9_]{0,47}", k)
                    and k not in {"unit", "limit", "value"} for k in keys)
            and len(set(keys)) == len(keys), "Specify one to five distinct member key columns")
    date_field = formula.get("date_key", "date" if "date" in keys else None)
    if "date_key" in formula:
        require(isinstance(date_field, str) and date_field in keys, "Specify a date_key drawn from the listed keys")
    dates = {k for k in keys if re.search(r"(?:^|_)(?:day|date)(?:_|$)", k)}
    require(not dates or dates == {date_field}, "Explicitly map the day column with date_key before relying on the period")
    require(unit != "UTC_minute_of_day" or date_field is not None,
            "Identify the calendar date of each timed observation")
    require(field(test, "op") in OPS, "Unsupported population comparator")
    return keys, test["op"]


def _table(raw, keys, column, unit, first, last, strict, date_field):
    """Do not join by row order or concatenate fields into an ambiguous string."""
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = next(reader, [])
    expected = [*keys, column, "unit"]
    require(len(header) == len(expected) and set(header) == set(expected),
            "Use these columns exactly once: " + ", ".join(expected))
    rows = defaultdict(list)
    issues, excluded = {}, []
    for n, body in enumerate(reader, 1):
        require(n <= 10000, "Scope the population to at most 10000 records per snapshot")
        line = reader.line_num
        require(len(body) == len(header), "Wrong number of fields at line " + str(line))
        record = dict(zip(header, body))
        key = tuple(record[k] for k in keys)
        value = None
        if strict:
            require(record["unit"] == unit, "Confirm the unit at line " + str(line))
            if date_field is not None:
                day = record[date_field]
                try:
                    permitted = day == date.fromisoformat(day).isoformat() and first <= day <= last
                except ValueError:
                    permitted = False
                require(permitted, "Confirm the measurement date and period at line " + str(line))
        try:
            for k in keys:
                require(record[k].isprintable() and len(field(record, k)) <= 120, "Invalid member identifier")
            if date_field is not None:
                day = record[date_field]
                require(day == date.fromisoformat(day).isoformat(), "Use an ISO calendar date")
                if not first <= day <= last:
                    excluded.append({"key": list(key), "column": column, "line": line,
                                     "reason": "Date outside the measurement period"})
                    continue
            require(record["unit"] == unit, "Reconcile the unit with the applicable rule")
            value = number(record[column])
            if unit == "UTC_minute_of_day":
                require(date_field is not None and value.denominator == 1 and 0 <= value < 1440,
                        "Use a UTC date and whole minutes from 0 to 1439")
        except ValueError as exc:
            value = None
            issues.setdefault(key, {})[line] = f"{column} line {line} · {exc}"
        rows[key].append((line, record[column], value))
    return rows, issues, excluded


def population(rule, roster, observed, unit, first, last):
    keys, op = validate(rule, unit)
    strict = rule["formula"].get("scope_policy", "strict") == "strict"
    date_field = rule["formula"].get("date_key", "date" if "date" in keys else None)
    targets, roster_problems, outside = _table(roster, keys, "limit", unit, first, last, strict, date_field)
    require(targets, "A universal positive conclusion needs a nonempty eligible roster")
    events, event_problems, extra = _table(observed, keys, "value", unit, first, last, strict, date_field)
    rows = []
    for key in sorted(targets.keys() | events.keys()):
        limits, actual = targets.get(key, []), events.get(key, [])
        state, why = "HOLD", ""
        defects = event_problems.get(key, {})
        problems = [*roster_problems.get(key, {}).values(), *defects.values()]
        # An invalid or duplicate sibling must not erase a usable observation.
        # A direction can challenge other records, but only a unique comparison
        # can establish compliance or a counterexample on its own.
        readings = []
        directions = set()
        for line, raw, value in actual:
            if value is None:
                detail = dict(line=line, state="UNUSABLE", reason=defects[line])
            elif len(limits) != 1 or limits[0][2] is None:
                detail = dict(line=line, state="UNTESTED", reason="No unique usable limit")
            else:
                vote = "PASS" if OPS[op](value, limits[0][2]) else "FAIL"
                directions.add(vote)
                detail = dict(line=line, state=vote)
            readings.append(detail)
        opposed = len(directions) > 1
        if opposed:
            state = "CONFLICT"
            why = " | ".join(["Opposing observations for one key", *problems])
        elif problems:
            why = " | ".join(problems)
        elif not limits:
            why = "Unmatched observation"
        elif len(limits) != 1:
            why = "Duplicate roster key"
        elif not actual:
            why = "Missing observation"
        elif len(actual) != 1:
            # A single row must represent each member in this specific preset.
            # Do not silently keep the first, last or best event.
            why = "Duplicate observation"
        else:
            ok = OPS[op](actual[0][2], limits[0][2])
            state, why = ("PASS", "Meets the rule") if ok else ("FAIL", "Confirmed counterexample")
        rows.append({"key": list(key), "limits": [x for _, x, _ in limits],
                     "observations": [x for _, x, _ in actual], "verdict": state, "reason": why,
                     "measurements": readings, "directions": sorted(directions), "possible_violation": state == "HOLD" and "FAIL" in directions,
                     "roster_lines": [line for line, _, _ in limits],
                     "source_lines": [line for line, _, _ in actual]})
    states = {r["verdict"] for r in rows}
    overall = next(s for s in ("FAIL", "CONFLICT", "HOLD", "PASS") if s in states)
    counts = {s: sum(r["verdict"] == s for r in rows) for s in ("PASS", "FAIL", "HOLD", "CONFLICT")}
    return {"verdict": overall, "execution": True, "keys": keys, "unit": unit, "op": op,
            "out_of_period": outside + extra,
            "eligible_keys": len(targets), "observed_keys": len(events), "counts": counts, "rows": rows,
            "reason": {"PASS": "Every eligible key has one qualifying observation",
                       "FAIL": "At least one confirmed member violates the rule",
                       "HOLD": "Reconcile the roster and every unmatched or duplicated key",
                       "CONFLICT": "Reconcile opposing observations for the same member"}[overall]}


def resolve_members(routes):
    """Find a conclusive negative or a dispute. A positive still needs complete routes."""
    outcomes = defaultdict(set)
    conclusive = set()
    for route in routes:
        for row in route.get("rows", []):
            key = tuple(row["key"])
            outcomes[key].update(row.get("directions", []))
            if row["verdict"] != "HOLD":
                outcomes[key].add(row["verdict"])
                if row["verdict"] == "FAIL":
                    conclusive.add(key)
    conflicts, failures = [], []
    for key, observed in sorted(outcomes.items()):
        if "CONFLICT" in observed or {"PASS", "FAIL"} <= observed:
            conflicts.append(list(key))
        elif key in conclusive:
            failures.append(list(key))
    return failures, conflicts
