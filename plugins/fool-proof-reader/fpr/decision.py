"""Execute linked checks. Keep conditional observations separate from governing results."""
import csv
import io
from itertools import combinations

from .compute import snapshot
from .docket import route_keys
from .io import parse, require, valid_keys
from .population import population, resolve_members, validate as validate_population
from .rules import _applicable, _Gap, verify
from .provision import overlaps


def _reported(raw, metric, unit):
    data, excluded = snapshot(raw)
    require(not excluded and metric in data, "Identify the published metric without exclusions")
    require(data[metric][1] == unit, "Reconcile the unit in the published row")
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True):
        if row["id"] == metric:
            return row["amount"]
    raise ValueError("Missing published row")


def _number(context, check, store, source):
    register = check["rule"]
    if "report" in check:
        value = _reported(store.raw[check["report"]], check["metric"], check["unit"])
    else:
        value = check["asserted"]
    query = {**context, "check": check["id"], "unit": check["unit"], "asserted": value,
             "claim": check["question"], "source_ref": store.records[source]["locator"],
             "source_sha256": store.records[source]["sha256"]}
    answer = verify(query, store.raw[register], store.records[register]["sha256"], store.raw[source])
    return {k: v for k, v in answer.items() if k in (
        "execution", "verdict", "reason", "inputs", "result", "alternatives", "exact", "unit",
        "wrong_unit", "missing", "unexpected", "reused_ids", "case_sha256", "engine", "context_only")}


def _every(context, check, store, source, rules):
    def assess(r):
        return population(r, store.raw[check["roster"]], store.raw[source], check["unit"],
                          context["period_from"], context["as_of"])
    if len(rules) == 1:
        return assess(rules[0])
    conditional = []
    for rule in rules:
        try:
            validate_population(rule, check["unit"])
            result = assess(rule)
            conditional.append({"rule": rule, **result})
        except (csv.Error, ValueError) as exc:
            conditional.append({"rule": rule, "verdict": "HOLD", "execution": False, "reason": str(exc)})
    return {"verdict": "HOLD", "execution": False, "reason": "Check precedence", "alternatives": conditional}


def _enough(sources, minimum, store):
    return bool(sources) and (minimum == 1 or any(store.separate(a, b) for a, b in combinations(sources, 2)))


def _weigh(out, check, store):
    routes = out["routes"]
    count = check.get("confirmations", 1)
    affirmative = [r["input"] for r in routes if r["verdict"] == "PASS"]
    contrary = [r["input"] for r in routes if r["verdict"] == "FAIL"]
    disputed = [r for r in routes if r["verdict"] == "CONFLICT"]
    if len(out["provisions"]) != 1:
        if out.get("authority_conflict"):
            names = sorted({k for r in routes for k in r["unavailable"]})
            gap = (". Also missing or unavailable · " + ", ".join(names)) if names else ""
            return "CONFLICT", "Applicable rules differ. Resolve authority before relying on a result" + gap
        return "HOLD", "Resolve overlapping rules or complete their definitions"
    if check["kind"] == "every":
        bad, conflicts = resolve_members(routes)
        out.update(counterexamples=bad, disputed_keys=conflicts)
        # The evidence threshold applies to the same member. A dispute over
        # another member does not erase an independently established violation.
        support = {}
        for route in routes:
            for item in route.get("rows", []):
                if item["verdict"] == "FAIL":
                    support.setdefault(tuple(item["key"]), []).append(route["input"])
        verified = [key for key in bad if _enough(support[tuple(key)], count, store)]
        out["confirmed_counterexamples"] = verified
        # A single violation decides "all" but may not establish an exact count.
        # Never add counts across copies or treat unmatched records as passes.
        eligible = [r for r in routes if r.get("rows")]
        complete = [r["input"] for r in eligible if _complete(r)]
        exact = (not conflicts and len(bad) == len(verified)
                 and _enough(complete, count, store))
        out["exception_count"] = {
            "minimum": len(verified) if eligible else None,
            "exact": len(verified) if exact else None,
            "eligible": eligible[0]["eligible_keys"] if exact else None,
            "complete_inputs": complete,
            "scope": "Distinct keys in the declared roster under this rule only",
        }
        if verified:
            return "FAIL", "Confirmed member violates the requirement. See " + " / ".join(verified[0])
        if conflicts:
            return "CONFLICT", "Reconcile opposing observations for " + " / ".join(conflicts[0])
        if bad:
            return "HOLD", "Obtain the required independent confirmation for the possible violation"
    else:
        amounts = {r["exact"] for r in routes if r.get("execution") and "exact" in r}
        if disputed or (affirmative and contrary) or len(amounts) > 1:
            return "CONFLICT", "Reconcile the different measurements or provisions before choosing one"
        if _enough(contrary, count, store):
            return "FAIL", "The applicable calculation contradicts the assertion"
    if any(store.records[k]["status"] == "DAMAGED" for r in routes for k in r["sources"]):
        return "HOLD", "Reconcile changed or missing snapshots before clearing the check"
    if _enough(affirmative, count, store):
        return "PASS", "The applicable test is satisfied on the required evidence"
    if affirmative or contrary:
        if any(set(pair) <= {r["input"] for r in routes} for pair in store.unresolved_pairs):
            return "HOLD", "Identical content under different declared origins. Have the accountable reviewer confirm independent collection"
        return "HOLD", "Obtain an independent confirmation. Records with a shared origin cannot count twice"
    pending = next((row for r in routes for row in r.get("rows", []) if row.get("possible_violation")), None)
    if pending is not None:
        return "HOLD", "Reconcile a possible violation · " + " / ".join(pending["key"]) + " · " + pending["reason"]
    example = next((row for r in routes for row in r.get("rows", []) if row["verdict"] == "HOLD"), None)
    if example is not None:
        return "HOLD", example["reason"] + " · " + " / ".join(example["key"])
    return "HOLD", routes[0]["reason"]


def _complete(attempt):
    """Opening a table does not complete every requested comparison."""
    if not attempt["execution"]:
        return False
    if "rows" not in attempt:
        return True
    return bool(attempt["rows"]) and all(r["verdict"] in ("PASS", "FAIL") for r in attempt["rows"])


def assess(case, check, store, prior):
    """A result for a check never substitutes for its missing prerequisites."""
    blocked = [x for x in check.get("after", []) if prior[x]["verdict"] != "PASS"]
    out = {"id": check["id"], "question": check["question"], "kind": check["kind"],
           "criterion": check["criterion"], "challenge": check["challenge"],
           "after": check.get("after", []), "blocked_by": blocked, "routes": [], "screening": [],
           "provisions": [], "verdict": "HOLD", "metric": check.get("metric"),
           "unit": check.get("unit"), "confirmations": check.get("confirmations", 1)}
    for source in check["inputs"]:
        keys = route_keys(check, source)
        gaps = [s for s in store.sources(keys) if s["status"] != "READY"]
        out["routes"].append({"input": source, "sources": keys, "execution": False, "performed": False, "verdict": "HOLD",
                              "unavailable": [s["id"] for s in gaps],
                              "reason": " | ".join(s["id"] + " · " + s["reason"] for s in gaps)
                                        or "Awaiting the applicable check"})
    if blocked:
        out["reason"] = "Resolve prerequisite " + ", ".join(blocked)
        return out
    if check["kind"] == "judgment":
        out["reason"] = "Review the interpretation and alternatives. No automatic decision"
        return out
    register = check["rule"]
    context = {k: case[k] for k in ("origin", "scope", "purpose", "population", "period_from", "as_of")}
    context["metric"] = check["metric"]
    out["selection_basis"] = "Approval, metric, scope, purpose, population and full period, before calculation"
    if register not in store.raw:
        out["reason"] = "Resolve the governing record " + register + ". " + store.records[register]["reason"]
        return out
    try:
        registry = parse(store.raw[register].decode("utf-8-sig"))
        valid_keys(registry, ["rules"])
        require(isinstance(registry["rules"], list) and 1 <= len(registry["rules"]) <= 100,
                "Provide a register with one to 100 entries")
        selection = {"context": context}
        try:
            rules = _applicable(context, registry["rules"], selection)
        finally:
            out["screening"] = selection.get("screening", [])
        require(len(rules) <= 8, "Resolve excessive overlap between active rules")
        out["provisions"] = rules
        if len(rules) > 1:
            out["authority_conflict"], out["incomplete_provisions"] = overlaps(rules, check)
    except (_Gap, ValueError) as exc:
        out["reason"] = "Resolve the rule. " + str(exc)
        return out
    for route in out["routes"]:
        if route["unavailable"]:
            continue
        source = route["input"]
        try:
            if check["kind"] == "every":
                result = _every(context, check, store, source, rules)
            else:
                result = _number(context, check, store, source)
            route.update(result)
            if len(rules) > 1:
                options = route.get("alternatives", [])
                route["conditional_execution"] = (len(options) == len(rules)
                                                   and all(r.get("execution") for r in options))
                if out["authority_conflict"]:
                    route.update(verdict="CONFLICT", reason="Establish precedence between competing provisions")
                elif out["incomplete_provisions"]:
                    route.update(verdict="HOLD", reason="Complete or reconcile the competing tests")
                else:
                    route.update(verdict="HOLD", reason="Confirm which version with equivalent terms controls")
        except (ValueError, csv.Error) as exc:
            route["reason"] = "Resolve the input. " + str(exc)
    for route in out["routes"]:
        route["performed"] = _complete(route) or bool(route.get("conditional_execution")
                                                    and all(_complete(a) for a in route["alternatives"]))
    out["verdict"], out["reason"] = _weigh(out, check, store)
    return out
