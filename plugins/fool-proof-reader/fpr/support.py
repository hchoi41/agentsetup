"""Price before opening, then test required citations without approving any conclusion."""
from .claims import _names
from .coverage import coverage
from .io import require


def _estimate(groups, budget):
    costs = {k: 1 for paths in groups.values() for path in paths for k in path}
    cover = coverage(groups, costs)
    unknown = cover["unpriced_questions"]
    candidate = cover["sources"]
    minimum = len(candidate) if cover["optimal"] and not unknown else None
    if budget is None:
        fit = "UNLIMITED"
    elif unknown:
        fit = "UNKNOWN"
    elif len(candidate) <= budget:
        fit = "YES"
    elif minimum is None:
        fit = "UNKNOWN"
    else:
        fit = "NO"
    return {"minimum": minimum, "budget_fit": fit, "candidate": candidate, "routes": cover["selected_routes"],
            "missing_definitions": unknown, "exact_search": cover["optimal"]}


def _gaps(groups, seen):
    absent = {}
    for name, paths in groups.items():
        needs = {frozenset(path) - seen for path in paths}
        if frozenset() not in needs:
            absent[name] = sorted([sorted(g) for g in needs], key=lambda items: (len(items), items))
    return absent


def access(plan, *, budget=None, opened=None, cited=None):
    """A one-way barrier against unsupported positive findings. Never a proof of truth."""
    require(budget is None or type(budget) is int and 0 <= budget <= 100000,
            "Specify a nonnegative whole number of record openings up to 100000")
    require((opened is None) == (cited is None), "Supply both --opened and --cited, using empty lists when needed")
    claims = {"claim:" + s["check"]["id"]: s["check"]["evidence"] for s in plan["execution_order"]}
    requested = {"request:" + x["user"]["id"]: x["user"].get("evidence", [])
                 for x in plan.get("comparison", []) if "user" in x}
    all_items = {**claims, **requested}
    require(len(all_items) <= 256 and
            sum(len(path) for paths in all_items.values() for path in paths) <= 8192,
            "Split this large collection plan into smaller reviews")
    core = _estimate(claims, budget)
    joint = _estimate(all_items, budget)
    from .passages import requirements
    out = {"budget": budget, "claim": core, "combined": joint, "phase": "PLAN",
           "requests_sha256": requirements(plan)[1],
           "limit": ("Proposed positive proof routes only. An inventory lists locations only. "
                     "Record IDs cannot establish actual access, contents, independence or completeness. "
                     "COVERED never approves the claim or completes a procedure. Apply the governing rule separately.")}
    if core["budget_fit"] == "NO":
        out["next"] = "The positive claim needs more records. Narrow the scope explicitly or leave the conclusion open."
    elif joint["budget_fit"] != "YES" and budget is not None:
        out["next"] = "Resolve the extra requested evidence or budget. Keep unperformed work open."
    else:
        out["next"] = "Confirm the proposed routes and check the contents, including applicable authority."
    if opened is None:
        return out
    seen = set(_names(opened))
    references = set(_names(cited))
    gaps = _gaps(claims, references & seen)
    unfinished = _gaps(requested, seen)
    stray = sorted(references - seen)
    excess = max(0, len(seen) - budget) if budget is not None else 0
    missing_from_plan = sorted(seen - {x for paths in all_items.values() for path in paths for x in path})
    blocked = bool(gaps or stray or unfinished or excess)
    if excess:
        out["next"] = "Flag the budget overrun. Keep the original access history."
    elif stray:
        out["next"] = "Reconcile references to unopened records. Do not rely on them."
    elif gaps:
        out["next"] = "Withhold a positive finding. Check and cite a complete route for every missing condition."
    elif unfinished:
        out["next"] = "Keep the requested work open. An alternative record cannot complete the specified procedure."
    else:
        out["next"] = "Verify the records, apply the governing rule and reconcile counterevidence before deciding."
    out.update(phase="ACCESS", controls="BLOCKED" if blocked else "COVERED",
               claim_records="MISSING" if gaps or stray else "COVERED",
               opened=list(opened), cited=list(cited), missing_for_claim=gaps, missing_for_requests=unfinished,
               citations_without_access=stray, over_budget=excess, opened_outside_plan=missing_from_plan)
    return out
