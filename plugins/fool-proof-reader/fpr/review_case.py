"""Join an approved case specification to the evidence and recompute the scoped finding."""
from itertools import combinations

from .claims import plan
from .explain import explain
from .dependence import test_loss
from .compute import ENGINE, digest
from .acquisition import choose
from .decision import _weigh, assess
from .docket import requests, validate
from .evidence import Evidence, MAX_CASE, hexpin
from .io import parse, require
from .rules import _key


def conjunction(states):
    """Conflicts here concern different necessary claims. Same-claim conflicts resolve first."""
    seen = set(states)
    require(seen and seen <= {"PASS", "FAIL", "HOLD", "CONFLICT"}, "Expected at least one actual finding")
    return next(s for s in ("FAIL", "CONFLICT", "HOLD", "PASS") if s in seen)


def _procedures(items, results, store):
    """Evaluate the exact route requested, separately from alternative evidence."""
    actions = []
    for u in items:
        key = u.get("reading", u.get("maps_to"))
        linked = results.get(key)
        record = {"user": u, "status": "OPEN", "finding": "HOLD", "performed_on": []}
        if linked is None:
            why = "Retain the original item. Map or perform it separately"
        elif u.get("relation") == "incompatible" and "reading" not in u:
            why = "Specify and evaluate the requested interpretation separately"
        elif u.get("criterion") != linked["criterion"]:
            why = "Confirm the intended criterion and test the user's version separately"
        elif "evidence" not in u:
            why = "Record which proof or procedure the user requested"
        else:
            active = [r for r in linked["routes"] if r["performed"]]
            supplied = {s for r in active for s in r["sources"]}
            selected = set()
            for path in u["evidence"]:
                if set(path) <= supplied:
                    named = {r["input"] for r in active if r["input"] in path}
                    selected.update(named or {r["input"] for r in active})
            if selected:
                subset = dict(linked, routes=[r for r in active if r["input"] in selected])
                finding, why = _weigh(subset, linked, store)
                record.update(status="DONE", finding=finding, performed_on=sorted(selected))
                record["conditional_tests"] = [dict(input=r["input"], rule=a["rule"]["id"],
                                                    version=a["rule"]["version"], finding=a["verdict"])
                                                for r in subset["routes"] for a in r.get("alternatives", [])]
            else:
                why = "Run the requested procedure on its own evidence"
                pending = {s for path in u["evidence"] for s in path}
                for route in linked["routes"]:
                    if route["input"] in pending and not route["performed"]:
                        attempts = route.get("alternatives") or [route]
                        for attempt in attempts:
                            rows = attempt.get("rows", [])
                            gap = next((row for row in rows if row["verdict"] in ("HOLD", "CONFLICT")), None)
                            if gap:
                                compared = sum(row["verdict"] in ("PASS", "FAIL") for row in rows)
                                total = attempt["eligible_keys"]
                                why = (route["input"] + f" · {compared} of {total} members compared · " +
                                       " / ".join(gap["key"]) + " · " + gap["reason"])
                                record["compared"] = compared
                                record["eligible"] = total
                                record["first_gap"] = gap["key"]
                                break
                            if not attempt.get("execution") and attempt.get("reason"):
                                prefix = route["input"] + " · "
                                why = attempt["reason"] if attempt["reason"].startswith(prefix) else prefix + attempt["reason"]
                                break
                        if "first_gap" in record:
                            break
        record["reason"] = why
        actions.append(record)
    return actions


def _joint(results, actions):
    """One condition retains a finding only when every required reading supports it."""
    joint = {k: r["verdict"] for k, r in results.items()}
    differing = []
    for action in actions:
        item = action["user"]
        if item.get("relation") != "incompatible":
            continue
        original, alternate = item["maps_to"], item.get("reading")
        first, second = results[original]["verdict"], action["finding"]
        if alternate:
            whole = joint.pop(alternate)
            if whole != second:
                second = "HOLD"
        if not alternate or action["status"] != "DONE" or second != first:
            joint[original] = "HOLD"
        differing.append(dict(check=original, alternative=alternate, item=item["id"],
                              original=first, requested=action["finding"]))
    for record in differing:
        record["combined"] = joint[record["check"]]
    return joint, differing


def _options(results, actions, store, case):
    """Plan coverage only. Unavailable interpretation and integrity work remain explicit."""
    options = {}
    for key, result in results.items():
        if result["verdict"] not in ("HOLD", "CONFLICT"):
            continue
        choices = []
        if result["verdict"] == "HOLD" or result.get("authority_conflict"):
            for group in combinations(result["routes"], result["confirmations"]):
                if len(group) == 2 and not store.separate(group[0]["input"], group[1]["input"]):
                    continue
                entries = store.sources({s for r in group for s in r["sources"]})
                if all(s["status"] in ("READY", "MISSING") for s in entries):
                    missing = sorted({x for s in entries for x in s["missing"]})
                    if missing:
                        choices.append(missing)
        # A missing attachment cannot replace a judgment or resolve a conflict.
        if result["kind"] == "judgment" and choices:
            options[key + ":review"] = []
        if result.get("authority_conflict"):
            options[key + ":authority"] = []
        options[key] = choices
    for action in actions:
        if action["status"] != "OPEN":
            continue
        item = action["user"]
        choices = []
        for path in item.get("evidence", []):
            entries = store.sources(path)
            missing = sorted({x for s in entries for x in s["missing"]})
            if missing and all(s["status"] in ("READY", "MISSING") for s in entries):
                choices.append(missing)
        options["user:" + item["id"]] = choices
    return choose(options, case, store)


def _next(out, store):
    decisive = out["finding"]
    if out["prior_anchor"] in ("MISSING", "CHANGED"):
        return "Reconcile the first plan with the digest held before disclosure. Supply that digest with --prior-pin"
    if decisive == "FAIL":
        r = next(x for x in out["checks"] if out["joint_findings"].get(x["id"]) == "FAIL")
        card = next(x for x in out["evidence_cards"] if x["check"] == r["id"])
        if card["locations"]:
            return "Trace " + r["id"] + " using " + " and ".join(card["locations"][:2]) + " before relying on the claim"
        return "Review " + r["id"] + " before relying on the statement. " + r["reason"]
    if decisive == "CONFLICT":
        r = next(x for x in out["checks"] if out["joint_findings"].get(x["id"]) == "CONFLICT")
        return r["id"] + " · " + r["reason"]
    for row in store.records.values():
        if row["status"] == "DAMAGED":
            return row["id"] + " · " + row["reason"]
    if out["retrieval"]["unknown_costs"]:
        return "Compare the feasible routes. Missing cost in minutes for " + ", ".join(out["retrieval"]["unknown_costs"])
    if out["retrieval"]["sources"]:
        key = out["retrieval"]["sources"][0]
        return "Obtain " + key + " · " + store.records[key]["locator"]
    if out["procedures"] == "OPEN":
        issue = next(a for a in out["user_checks"] if a["status"] == "OPEN")
        return issue["user"]["id"] + " · " + issue["reason"]
    if decisive == "PASS" and out["user_finding"] not in (None, "PASS"):
        a = next(a for a in out["user_checks"] if a["finding"] != "PASS")
        return a["user"]["id"] + " · reconcile the requested check · " + a["reason"]
    if decisive == "HOLD":
        for item in out["readings"]:
            if item["combined"] == "HOLD":
                return "Settle the competing interpretations of " + item["check"] + " and " + item["item"]
        r = next((x for x in out["checks"] if x["verdict"] == "HOLD"), None)
        if r:
            return r["id"] + " · " + r["reason"]
        return "Resolve the remaining scope or integrity question"
    if not out["basis_confirmed"]:
        return "Confirm the completeness and independence of the plan with the responsible reviewer"
    return "Keep the reviewed snapshots together. Recheck after any change"


def _evaluate(case, planning, store):
    by_id = {r["id"]: r for r in case["checks"]}
    results = {}
    for step in planning["execution_order"]:
        cid = step["check"]["id"]
        results[cid] = assess(case, by_id[cid], store, results)
    actions = _procedures(case.get("user", []), results, store)
    procedure = ("NONE" if not actions else "OPEN" if any(r["status"] == "OPEN" for r in actions) else "DONE")
    combined, differences = _joint(results, actions)
    checks_result = conjunction(combined.values())
    return results, actions, procedure, combined, differences, checks_result


def review(raw, pin, read, prior_pin=None, *, sensitivity=False, pair_loss=False):
    """The expected case digest is supplied outside the documents being tested."""
    require(isinstance(raw, bytes) and 0 < len(raw) <= MAX_CASE, "Supply a case up to one MiB")
    actual = digest(raw)
    if pin is None or hexpin(pin) != actual:
        why = ("Obtain the reviewed case digest from a separate trusted record" if pin is None else
               "Case differs from the reviewed version. Reconcile the changes")
        return {"verdict": "HOLD", "finding": "HOLD", "procedures": "UNKNOWN",
                "case_sha256": actual, "reason": why, "next": why, "executed": False,
                "limit": "No evidence paths were opened. A checksum alone cannot establish approval."}

    case = parse(raw.decode("utf-8-sig"))
    packet, design = validate(case)
    require(prior_pin is None or 'prior' in case, 'Supply a prior digest only with the original comparison plan')
    anchor = 'NOT CLAIMED'
    if 'prior' in case:
        embedded = hexpin(case['prior']['design_sha256'])
        anchor = ('MISSING' if prior_pin is None else
                  'MATCH' if hexpin(prior_pin) == embedded else 'CHANGED')
    anchored = anchor in ('NOT CLAIMED', 'MATCH')
    store = Evidence(case["sources"], case["origin"], read, case)
    inventory = {k: store.records[k]["locator"] for k in store.raw}
    planning = plan(packet, inventory, requests(case))
    results, actions, procedure, combined, differences, checks_result = _evaluate(case, planning, store)
    basis = case["basis"]
    accepted = basis["confirmed"] and _key(basis["origin"]) != _key(case["origin"])
    finding = checks_result
    user_finding = None
    if actions:
        user_finding = conjunction(a["finding"] for a in actions)
    damaged = [key for key, r in store.records.items() if r["status"] == "DAMAGED"]
    incomplete = procedure == "OPEN" or user_finding not in (None, "PASS")
    verdict = "HOLD" if not accepted or not anchored or (finding == "PASS" and (incomplete or damaged)) else finding
    mode = case["mode"]
    boundary = "Requested checks only" if mode == "only" else "Mandatory conditions in the reviewed plan"
    comparison = "None"
    if mode == "compare":
        comparison = {
            "NOT CLAIMED": "Informed comparison. Earlier isolation has not been demonstrated",
            "MATCH": "Earlier plan matches the separate digest. Check time and session separation independently",
            "CHANGED": ("Plan digests differ. Cause and timing are not established. "
                        "Treat the comparison as informed and reconcile the two records"),
            "MISSING": "Earlier plan is not anchored. Treat the comparison as informed",
        }[anchor]
    conditions = [key for key, val in combined.items() if val == finding and finding != "PASS"]
    open_items = [a["user"]["id"] for a in actions if a["status"] == "OPEN"]
    message = mode.title() + " · " + boundary + " · " + finding
    if not accepted or not anchored:
        message += " conditional"
    if conditions:
        message += " · " + ", ".join(conditions)
    message += " · review " + verdict
    if not accepted:
        message += " · scope review pending"
    if not anchored:
        message += " · prior plan " + anchor.lower()
    if open_items:
        message += " · requested work open on " + ", ".join(open_items)
    if mode == "compare" and user_finding != finding:
        message += " · user list " + user_finding + ", combined finding " + finding
    if damaged:
        message += " · reconcile " + ", ".join(damaged)
    out = {"verdict": verdict, "finding": finding, "procedures": procedure, "headline": message,
           "claim": case["claim"], "scope": case["scope"], "boundary": boundary, "mode": mode,
           "purpose": case["purpose"], "population": case["population"], "origin": case["origin"], "period_from": case["period_from"],
           "as_of": case["as_of"], "case_sha256": actual, "design_sha256": design,
           "engine": ENGINE, "conditional_checks": checks_result, "basis": basis, "basis_confirmed": accepted,
           "executed": any(r["performed"] or any(a.get("execution") for a in r.get("alternatives", []))
                           for x in results.values() for r in x["routes"]),
           "planning": planning, "checks": list(results.values()), "sources": list(store.records.values()),
           "user_checks": actions, "user_finding": user_finding, "comparison": comparison,
           "joint_findings": combined, "readings": differences,
           "prior_anchor": anchor, "prior_pin": prior_pin,
           "prior": case.get("prior"), "outside": case.get("outside", []),
           "damaged": damaged, "retrieval": _options(results, actions, store, case),
           "limit": "Scope, origins, periods and rules rely on reviewer declarations. No automated authentication, causal judgment or authorization."}
    out["independence_relied_on"] = [dict(sources=list(pair), reference=store.separately_confirmed[frozenset(pair)])
                                     for pair in sorted(store.independence_relied_on)]
    out["independence_questions"] = [list(p) for p in sorted(store.unresolved_pairs)]
    out["evidence_cards"] = [explain(item, store.records) for item in out["checks"]]
    out["next"] = _next(out, store)
    if sensitivity or pair_loss:
        out["sensitivity"] = test_loss(out, store, lambda view: _evaluate(case, planning, view), pairs=pair_loss)
    return out
