"""Check one assertion against a separately supplied, scoped register of numerical rules."""
import csv
import operator
import re
from datetime import date
from fractions import Fraction
from unicodedata import normalize

from .compute import ENGINE, digest, evaluate, number, rounded, snapshot
from .io import dump, field, json_only, parse, require, valid_keys

OPS = {"gt": operator.gt, "ge": operator.ge, "lt": operator.lt,
       "le": operator.le, "eq": operator.eq}
CASE = ("check", "claim", "origin", "metric", "scope", "as_of", "unit", "asserted",
        "source_ref", "source_sha256")
RULE = ("id", "version", "metric", "scope", "from", "through", "status", "origin",
        "authority", "reference", "definition", "exceptions", "units", "exclude", "formula", "test", "constants", "context_only", "purposes", "population")


class _Gap(Exception):
    pass


def _need(condition, message):
    if not condition:
        raise _Gap(message)


def _key(text):
    return " ".join(normalize("NFKC", text).casefold().split())


def _known(item, key):
    value = item.get(key)
    _need(value is not None and value != "", "Identify the missing " + key)
    field(item, key)
    require(value.isprintable(), "Use printable text for " + key)
    _need(_key(value) not in {"unknown", "none", "null", "tbd", "n/a", "?", "-", "미정", "미상",
                              "unverified", "unspecified", "missing", "unconfirmed", "미확인"},
          "Resolve the unknown " + key)
    return value


def _day(item, key):
    day = _known(item, key)
    require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day), "Use YYYY-MM-DD for " + key)
    return date.fromisoformat(day)


def _match_pin(raw, expected, label):
    _need(expected is not None, "Obtain the independently recorded " + label + " digest")
    _need(type(expected) is str and bool(re.fullmatch(r"[a-fA-F0-9]{64}", expected)),
          "Malformed " + label + " digest. Supply 64 hexadecimal digits")
    return expected.lower() == digest(raw)


def _terms(rule):
    """Compare structured provisions after each one has been evaluated successfully."""
    test = dict(rule["test"])
    if "value" in test:
        test["value"] = str(number(test["value"]))
    constants = {k:str(number(v)) for k,v in rule.get("constants", {}).items()}
    return dump([rule["formula"], test, rule["units"], rule["exclude"], constants, rule.get("context_only", {})])


def _applicable(case, rules, out):
    day = _day(case, "as_of")
    first = _day(case, "period_from") if "period_from" in case else day
    require(first <= day, "Measurement period has reversed endpoints")
    out["context"]["period_from"] = first.isoformat()
    split_period = False
    identities = set()
    duplicates = []
    inactive = []
    candidates = []
    out["screening"] = []
    for row in rules:
        valid_keys(row, [], RULE)
        record = {k: row.get(k) for k in ("id", "version", "reference", "origin", "scope", "metric",
                                          "status", "from", "through")}
        out["screening"].append(record)
        if row.get("status") in ("draft", "withdrawn", "superseded"):
            record["finding"] = row["status"]
            # Incomplete drafts do not veto an unrelated approved rule.
            # Preserve a possible same-identity collision even if scope is unclear.
            def optional(key):
                try:
                    return _known(row, key)
                except (_Gap, ValueError):
                    return None
            identity = (optional("id"), optional("version"))
            if (None not in identity and
                    all(optional(k) in (None, case[k]) for k in ("metric", "scope"))):
                inactive.append(identity)
            continue
        metric, scope = _known(row, "metric"), _known(row, "scope")
        if (metric, scope) != (case["metric"], case["scope"]):
            record["finding"] = "Different metric or scope"
            continue
        if any(k in case for k in ("purpose", "population")) or any(k in row for k in ("purposes", "population")):
            purpose = _known(case, "purpose")
            cohort = _known(case, "population")
            allowed = row.get("purposes")
            _need(isinstance(allowed, list) and allowed, "Establish the provision's decision purpose")
            for item in allowed:
                _known({"purpose": item}, "purpose")
            group = _known(row, "population")
            record.update(purposes=allowed, population=group)
            if purpose not in allowed or group != cohort:
                record["finding"] = "Different decision purpose or population"
                continue
        if row.get("id") and row.get("version"):
            identity = (_known(row, "id"), _known(row, "version"))
            if identity in identities:
                duplicates.append(identity)
            identities.add(identity)
        status = _known(row, "status")
        start, end = _day(row, "from"), _day(row, "through")
        require(start <= end, "Reversed effective period")
        if start > day or end < first:
            record["finding"] = "Outside the effective period"
            continue
        _need(status == "approved", "Confirm approval status for all potentially applicable rules")
        for k in ("id", "version", "origin", "authority", "reference", "definition"):
            _known(row, k)
        _need(_key(row["origin"]) != _key(case["origin"]),
              "Obtain the rule from a source independent of the assertion")
        if start > first or end < day:
            record["finding"] = "Partial coverage"
            split_period = True
            continue
        record["finding"] = "In force"
        candidates.append(row)
    duplicates.extend(key for key in inactive if key in identities)
    if duplicates:
        raise _Gap("Resolve repeated or inconsistent records for "
                   + ", ".join(n + " version " + v for n, v in duplicates))
    _need(not split_period, "Rule coverage changes within the measurement interval. Reconcile amendments or split the period")
    _need(candidates, "Obtain an approved rule covering this metric, scope and measurement period")
    return candidates


def _predicate(test, asserted, actual):
    valid_keys(test, ["op"], ["value", "places", "rounding"])
    op = field(test, "op")
    if op == "reported":
        valid_keys(test, ["op", "places", "rounding"])
        expected = number(asserted)
        result = rounded(actual, test["places"], test["rounding"])
        require((expected * 10**test["places"]).denominator == 1,
                "Reported amount exceeds the precision of the governing rule")
        return {"display": result, "reported": asserted,
                "reported_minus_display": str(expected - Fraction(result))}, expected == Fraction(result)
    valid_keys(test, ["op", "value"])
    require(op in OPS, "Unsupported comparison")
    require(type(asserted) is bool, "A threshold claim must assert true or false")
    outcome = OPS[op](actual, number(test["value"]))
    return {"threshold_met": outcome, "asserted": asserted}, outcome == asserted


def _assess(case, row, source):
    """Do not infer a contradiction from missing or unevaluable provisions."""
    out = {"rule": row, "verdict": "HOLD", "execution": False}
    try:
        _need(row.get("exceptions") == [], "Check exceptions and obtain the applicable treatment")
        _need("asserted" in case and case["asserted"] is not None, "Identify the assertion to check")
        _need(isinstance(row.get("test"), dict) and row["test"].get("op") in (*OPS, "reported"),
              "Review this criterion manually or obtain an executable comparator")
        _need(all(row.get(k) is not None for k in ("formula", "units", "exclude")),
              "Provide the authorized formula, input units and explicit exclusions")
        out["source_ref"] = _known(case, "source_ref")
        _need(type(source) is bytes and source, "Obtain the scoped input CSV")
        out["source_sha256"] = digest(source)
        _need(_match_pin(source, case.get("source_sha256"), "source"),
              "Reconcile the source snapshot with its recorded digest")
        data, excluded = snapshot(source)
        units = row["units"]
        require(isinstance(units, dict) and units, "Rule needs a nonempty source ID to unit map")
        out["inputs"] = {k: {"exact": str(n), "unit": unit} for k, (n, unit) in data.items()}
        out["missing"] = sorted(units.keys() - data.keys())
        out["unexpected"] = sorted(data.keys() - units.keys())
        out["wrong_unit"] = sorted(k for k in data.keys() & units.keys() if data[k][1] != units[k])
        _need(not (out["missing"] or out["unexpected"] or out["wrong_unit"]),
              "Reconcile the listed input IDs and units with the rule")
        _need(excluded == row["exclude"], "Reconcile each excluded row and reason")
        constants = row.get("constants", {})
        require(isinstance(constants, dict), "Map approved constants to their exact input values")
        for name, amount in constants.items():
            _need(name in data and data[name][0] == number(amount),
                  "Reconcile the authorized constant for " + name)
        # Two applicable definitions can have different operand sets in one ledger.
        # The default still requires every included row to participate in the formula.
        contextual = row.get("context_only", {})
        require(isinstance(contextual, dict), "Map contextual fields to the reasons they do not enter this formula")
        if contextual:
            _need(set(contextual) < data.keys() and not set(contextual).intersection(constants),
                  "Context rows must be present, separate from constants and leave actual operands")
            for k in contextual:
                _known(contextual, k)
            out["context_only"] = dict(contextual)
        actual, unit, reused = evaluate(row["formula"], {k: v for k, v in data.items() if k not in contextual})
        _need(unit == case["unit"], "Reconcile the reported unit with the formula result")
        details, matches = _predicate(row["test"], case["asserted"], actual)
        out.update(execution=True, exact=str(actual), unit=unit, reused_ids=reused, result=details,
                   verdict="PASS" if matches else "FAIL",
                   reason="Assertion matches the applicable test" if matches else
                          "Applicable evidence contradicts the assertion")
    except _Gap as exc:
        out["reason"] = str(exc)
    except (ValueError, csv.Error) as exc:
        out["reason"] = "Resolve the invalid rule or evidence before approval. " + str(exc)
    return out


def verify(case, register=None, pin=None, source=None):
    """A PASS is conditional on the supplied context, approved register and source provenance."""
    json_only(case)
    valid_keys(case, [], CASE + ("required_rule", "period_from", "purpose", "population"))
    out = {"verdict": "HOLD", "check": case.get("check"), "claim": case.get("claim"),
           "case_sha256": digest(dump(case).encode("utf-8")), "engine": ENGINE,
           "execution": False, "judgment": "REVIEW REQUIRED",
           "limit": "One structured assertion. Confirm source authenticity, data scope, rule transcription "
                    "and the mapping from the original words separately."}
    try:
        for key in ("check", "claim", "origin", "metric", "scope", "as_of", "unit"):
            _known(case, key)
        out["context"] = {k: case[k] for k in ("metric", "scope", "as_of", "origin", "unit")}
        for key in ("purpose", "population"):
            if key in case:
                out["context"][key] = _known(case, key)
        _need(type(register) is bytes and register, "Supply the independent governing register")
        out["register_sha256"] = digest(register)
        _need(_match_pin(register, pin, "register"),
              "Obtain the approved register digest independently and reconcile any change")
        registry = parse(register.decode("utf-8-sig"))
        valid_keys(registry, ["rules"])
        require(isinstance(registry["rules"], list), "Register needs a rules list")
        applicable = _applicable(case, registry["rules"], out)
        if len(applicable) > 1:
            alternatives = [_assess(case, provision, source) for provision in applicable]
            out["alternatives"] = alternatives
            gaps = [x["rule"]["id"] + " version " + x["rule"]["version"]
                    for x in alternatives if x["verdict"] == "HOLD"]
            if gaps:
                out["reason"] = "Resolve incomplete provisions for " + ", ".join(gaps)
            elif len({_terms(r) for r in applicable}) > 1:
                out.update(verdict="CONFLICT",
                           reason="Applicable provisions differ. Establish precedence even if today's answers coincide")
            else:
                out["reason"] = "Terms agree. Confirm which applicable rule and version governs"
            return out
        row = applicable[0]
        out["rule"] = row
        if "required_rule" in case:
            wanted = case["required_rule"]
            valid_keys(wanted, ["id", "version"])
            _need(all(row[k] == _known(wanted, k) for k in ("id", "version")),
                  "Reconcile the requested rule and version with the effective register")
        out.update(_assess(case, row, source))
    except _Gap as exc:
        out["reason"] = str(exc)
    except (ValueError, csv.Error) as exc:
        out["reason"] = "Resolve the invalid rule or evidence before approval. " + str(exc)
    return out
