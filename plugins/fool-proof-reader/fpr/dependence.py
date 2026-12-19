"""Withhold access in memory without modifying the reviewed case, its files or its recorded decision."""
from copy import copy
from itertools import combinations

from .io import require

LIMIT = ("Each row tests loss of access to one available record and its declared copies. "
         "These are hypothetical findings. Preserve all original evidence, including contradictions. "
         "No row grants clearance.")


def without(store, key):
    """Hold the original evidence screening fixed. Never rehabilitate an unsupported source."""
    result = copy(store)
    result.raw = dict(store.raw)
    result.records = dict(store.records)
    result.unresolved_pairs = set()
    result.independence_relied_on = set()
    omitted = set()
    # The store builds parents first. A descendant requiring any withheld input must be withheld too.
    for name, row in store.records.items():
        if name == key or omitted.intersection(row.get("parents", [])):
            omitted.add(name)
            result.raw.pop(name, None)
            if row["status"] == "READY":
                result.records[name] = dict(row, status="MISSING", missing=[key],
                                            reason="Excluded from the hypothetical comparison")
    return result, sorted(omitted)


def changes(before, after):
    return [{"id": k, "before": v, "after": after[k]} for k, v in before.items() if v != after[k]]


def details(row):
    pieces = [s["id"] + " " + s["before"] + " → " + s["after"] for s in row["changes"]]
    pieces += ["Request " + s["id"] + " " + s["before"] + " → " + s["after"]
               for s in row["requested"]]
    return "  /  ".join(pieces) if pieces else "No change in conditions or requested work"


def procedures(actions):
    return {a["user"]["id"]: a["status"] + " · " + a["finding"] for a in actions}


def _trial(original, base, actions, store, evaluate, names):
    view = store
    omitted = set()
    for key in names:
        view, blocked = without(view, key)
        omitted.update(blocked)
    checks, requested, status, joint, _, finding = evaluate(view)
    change = changes(base, {k: v["verdict"] for k, v in checks.items()})
    work = changes(actions, procedures(requested))
    return {"withheld": sorted(omitted), "finding": finding, "procedures": status,
            "changes": change, "requested": work,
            "joint": changes(original["joint_findings"], joint),
            "finding_changes": finding != original["finding"],
            "work_changes": status != original["procedures"] or bool(work)}


def test_loss(original, store, evaluate, *, pairs=False):
    ready = sorted(store.raw)
    # Evaluate each unordered pair once. The parent closure is independent of order.
    n = len(ready)
    trials = n + (n * (n - 1) // 2 if pairs else 0)
    require(not pairs or n <= 24, "Use up to 24 available records for paired loss, or run --sensitivity alone")
    slots = sum(max(len(r["provisions"]), 1) * len(r["routes"]) for r in original["checks"])
    require(trials * slots <= 8192 and
            sum(len(raw) for raw in store.raw.values()) * trials <= 256 * 1024**2,
            "Scope a smaller sensitivity check or omit the optional loss tests")
    base = {c["id"]: c["verdict"] for c in original["checks"]}
    actions = procedures(original["user_checks"])
    singles = {k: dict(source=k, **_trial(original, base, actions, store, evaluate, (k,))) for k in ready}
    rows = list(singles.values())
    out = {"limit": LIMIT, "baseline": original["finding"], "procedures": original["procedures"],
           "tested": n, "finding_changes": [r["source"] for r in rows if r["finding_changes"]],
           "work_changes": [r["source"] for r in rows if r["work_changes"]], "rows": rows}
    if pairs:
        records = []
        for a, b in combinations(ready, 2):
            item = _trial(original, base, actions, store, evaluate, (a, b))
            item.update(sources=[a, b], single_findings=[singles[a]["finding"], singles[b]["finding"]],
                        single_procedures=[singles[a]["procedures"], singles[b]["procedures"]])
            for field in ("finding", "work"):
                name = field + "_changes"
                item[field + "_only_together"] = item[name] and not (singles[a][name] or singles[b][name])
            records.append(item)
        out["pairs"] = {"tested": len(records), "rows": records,
                        "finding_only_together": [r["sources"] for r in records if r["finding_only_together"]],
                        "work_only_together": [r["sources"] for r in records if r["work_only_together"]],
                        "limit": ("A joint-only change requires both individual tests to leave that outcome unchanged. "
                                  "Each named pair removes its dependent copies too. Pairs can overlap. "
                                  "These are scenarios, never probabilities, corrections or approvals.")}
    return out
