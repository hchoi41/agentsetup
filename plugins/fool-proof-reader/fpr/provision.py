"""Recognize conflicting complete provisions before any underlying measurements are known."""
from .compute import MODES, PLACES, formula_unit, number
from .io import field, require, valid_keys
from .population import validate as validate_population
from .rules import OPS, _Gap, _known, _terms


def _numeric(rule, check):
    require(rule.get("exceptions") == [], "Resolve any exceptions before comparing the provisions")
    units, exclude = rule.get("units"), rule.get("exclude")
    constants, context = rule.get("constants", {}), rule.get("context_only", {})
    require(all(isinstance(t, dict) for t in (units, exclude, constants, context)) and units,
            "Provide the units and explicit exclusions for each provision")
    require(not (units.keys() & exclude.keys()), "Separate operands from excluded rows")
    require(constants.keys() <= units.keys() and context.keys() < units.keys()
            and not context.keys() & constants.keys(), "Reconcile the constants and contextual fields")
    for table in (exclude, units, context):
        for k in table:
            _known(table, k)
            field({"row": k}, "row")
    for amount in constants.values():
        number(amount)
    require(formula_unit(rule.get("formula"), {k: v for k, v in units.items() if k not in context})
            == check["unit"], "Reconcile the provision and its output unit")
    test = rule.get("test")
    if "report" in check:
        valid_keys(test, ["op", "places", "rounding"])
        require(test["op"] == "reported" and type(test["places"]) is int
                and 0 <= test["places"] <= PLACES and test["rounding"] in MODES,
                "Complete the convention for the reported amount")
    else:
        valid_keys(test, ["op", "value"])
        require(test["op"] in OPS, "Supply an executable threshold")
        number(test["value"])


def overlaps(rules, check):
    """Compare executable terms, independent of the availability of the ledger or event logs."""
    terms, unresolved = set(), []
    for rule in rules:
        try:
            if check["kind"] == "every":
                validate_population(rule, check["unit"])
            else:
                _numeric(rule, check)
            canonical = dict(rule)
            if check["kind"] == "every":
                canonical["formula"] = {"scope_policy": "strict", **rule["formula"]}
                if "date" in canonical["formula"]["keys"]:
                    canonical["formula"].setdefault("date_key", "date")
            # A difference in an explanation alone is not a different test.
            for key in ("context_only", "exclude"):
                canonical[key] = {k: True for k in rule.get(key, {})}
            terms.add(_terms(canonical))
        except (_Gap, ValueError) as exc:
            unresolved.append({"rule": rule["id"], "version": rule["version"], "reason": str(exc)})
    return len(terms) > 1, unresolved
