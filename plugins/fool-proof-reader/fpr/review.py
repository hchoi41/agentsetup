"""Review a declared evidence plan. This grades the record, not source authenticity."""
from fractions import Fraction
from unicodedata import normalize

from .compute import compute, digest
from .io import dump, field, require, valid_keys

METHODS = ("document", "data", "owner", "logic", "independent", "simulation")
OUTCOMES = ("support", "contradict", "uncertain", "unavailable", "skip")
DATA = ("database", "erp", "local")


def _origin(row):
    return " ".join(normalize("NFKC", field(row, "origin")).casefold().split())


def _from_run(row, run):
    """A computational check may never carry its own supplied result or status."""
    valid_keys(row, ["method", "reason", "source", "origin", "computed"], ["channel"])
    link = field(row, "computed")
    require((link, row["method"]) in (("formula", "data"), ("crosscheck", "independent")),
            "Link formula to data and crosscheck to independent")
    for key in ("reason", "source", "origin"):
        field(row, key)
    result = dict(row)
    if run["arithmetic_verdict"] == "HOLD":
        result.update(status="unavailable", reason="Arithmetic could not be completed")
    elif link == "formula" and run["executed"]:
        result["result"] = run["computed"] + " " + run["unit"]
        result["status"] = "support" if Fraction(run["reported_minus_computed"]) == 0 else "contradict"
    elif link == "crosscheck" and "crosscheck" in run and run["crosscheck"]["unit"] == run["unit"]:
        alt = run["crosscheck"]
        matched = (alt["exact"] == run["exact"] and Fraction(run["reported_minus_computed"]) == 0)
        result["result"] = alt["exact"] + " " + alt["unit"] + " before rounding"
        result["status"] = "support" if matched else "contradict"
    else:
        result["status"] = "unavailable"
        result["reason"] = "No usable execution for " + link
    result["source_sha256"] = run.get("source_sha256")
    result["same_input_recalculation"] = link == "crosscheck"
    return result


def grade(plan, source=None, report=None):
    valid_keys(plan, ["claim", "scope", "rigor", "resources", "required", "checks"],
               ["proxy", "required_channels", "calculation"])
    if not isinstance(plan["claim"], dict):
        field(plan, "claim")
    for k in ("scope", "rigor", "resources"):
        field(plan, k)
    require(plan["rigor"] in ("quick", "standard", "high"), "Rigor must be quick, standard or high")
    required = plan["required"]
    require(isinstance(required, list) and required and all(x in METHODS for x in required)
            and len(required) == len(set(required)), "List the distinct required methods in advance")
    require(isinstance(plan["checks"], list), "Checks must be a list")
    channels = plan.get("required_channels", [])
    require(isinstance(channels, list) and all(x in DATA for x in channels)
            and len(set(channels)) == len(channels), "List distinct required data channels")
    if "proxy" in plan:
        valid_keys(plan["proxy"], ["indicator", "rationale", "limit"])
        for k in ("indicator", "rationale", "limit"):
            field(plan["proxy"], k)
    coverage, support, against, gaps, cautions = set(), set(), set(), [], []
    support_origins, data_seen, channel_support = set(), set(), set()
    arithmetic = compute(plan["claim"], plan.get("calculation"), source, report)
    computed, execution_origins, supplemental = {}, set(), []
    manual_against = set()
    numeric = isinstance(plan["claim"], dict)
    for i, row in enumerate(plan["checks"], 1):
        require(type(row) is dict, f"Check {i} must be an object")
        if "computed" in row:
            row = _from_run(row, arithmetic)
            execution_origins.add(_origin(row))
            require(row["computed"] not in computed, "Each execution link can be used once")
            computed[row["computed"]] = row
        else:
            valid_keys(row, ["method", "status", "reason"], ["origin", "source", "result", "channel"])
        m, s = field(row, "method"), field(row, "status")
        field(row, "reason")
        require(m in METHODS and s in OUTCOMES, f"Unknown method or outcome in check {i}")
        coverage.add(m)
        if m == "data":
            channel = field(row, "channel")
            require(channel in DATA, f"Unknown data channel in check {i}")
            data_seen.add(channel)
        else:
            require("channel" not in row, "Only data checks have a channel")
        if s in ("support", "contradict", "uncertain"):
            for k in ("origin", "source", "result"):
                field(row, k)
        if numeric and s == "support" and m in ("data", "independent") and "computed" not in row:
            # Keep outside teams' declarations as provenance. They cannot replace an executed check.
            supplemental.append({"check": i, "method": m, "origin": row["origin"],
                                 "source": row["source"], "declared_result": row["result"],
                                 "note": "Supplemental declaration only. No execution credit."})
            continue
        if s == "support":
            support.add(m)
            if m == "data":
                channel_support.add(row["channel"])
            if row.get("computed") != "crosscheck":
                support_origins.add(_origin(row))
        elif s == "contradict":
            against.add(m)
            if "computed" not in row:
                manual_against.add(m)
        elif s == "uncertain":
            gaps.append(f"Unresolved check {i} ({m})")
        else:
            cautions.append({"check": i, "method": m, "status": s, "reason": row["reason"]})
    for row in supplemental:
        if _origin(row) in execution_origins or row["method"] not in support:
            gaps.append(f"Check {row['check']} needs a live calculation link for numerical {row['method']} support")
    if len(execution_origins) > 1:
        gaps.append("Both calculations use the same snapshot. Keep one shared origin")
    if "crosscheck" in computed and "formula" not in computed:
        gaps.append("A linked cross-check needs the primary data calculation")
    gaps.extend("Unaddressed method " + x for x in METHODS if x not in coverage)
    gaps.extend("Unaddressed channel " + x for x in DATA if x not in data_seen)
    gaps.extend("Required method lacks support " + x for x in required if x not in support)
    gaps.extend("Required channel lacks support " + c for c in channels if c not in channel_support)
    if plan["rigor"] == "high":
        if len(support_origins) < 2:
            gaps.append("High rigor requires two distinct supporting origins in this draft policy")
        if not {"independent", "simulation"} & support:
            gaps.append("High rigor requires a second procedure or a tested prediction in this draft policy")
    if against:
        verdict = "CONFLICT" if manual_against and support else "FAIL"
    else:
        verdict = "HOLD" if gaps or not support else "PASS"
    coverage_verdict = verdict
    blockers = []
    if isinstance(plan["claim"], dict) and not channel_support:
        blockers.append("No supporting data channel for this numerical claim")
    if arithmetic["verdict"] != "PASS":
        blockers.append(arithmetic["reason"])
    signals = {coverage_verdict, arithmetic["verdict"]}
    if "CONFLICT" in signals:
        verdict = "CONFLICT"
    elif "FAIL" in signals:
        verdict = "FAIL"
    elif blockers or "HOLD" in signals:
        verdict = "HOLD"
    else:
        verdict = "PASS"
    return {"verdict": verdict, "claim": plan["claim"], "scope": plan["scope"],
            "coverage_verdict": coverage_verdict, "arithmetic": arithmetic, "computed_checks": computed,
            "supplemental_declarations": supplemental,
            "plan_sha256": digest(dump(plan).encode("utf-8")), "blockers": blockers,
            "judgment": "REVIEW REQUIRED",
            "required": list(required), "required_channels": list(channels),
            "supported_channels": sorted(channel_support), "support": sorted(support), "contradict": sorted(against),
            "distinct_support_origins": len(support_origins), "gaps": gaps, "limitations": cautions,
            "proxy_used_in_verdict": False,
            "meaning": "Automated result for one structured claim and declared evidence coverage. "
                       "Assess authenticity, method, interpretation, prose and scope separately."}
