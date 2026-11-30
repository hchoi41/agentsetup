"""Deterministic gates (charter §6.1, §7, QA and commander's intent)."""
from __future__ import annotations

import json
import re

SEVERITIES = ("blocking", "major", "minor")
REVIEW_ROLES = ("accuracy_reviewer", "cold_reviewer", "accuracy_reviewer_2", "cold_reviewer_2")
DECISION_TYPES = ("plan_approval", "milestone", "finish")
ROLE_LETTER = {"accuracy_reviewer": "A", "accuracy_reviewer_2": "A", "cold_reviewer": "C", "cold_reviewer_2": "C"}
DECISION_FIELDS = ("id", "by", "matter", "could_issue_up", "authority", "intent", "importance",
                   "material_uncertainty", "checks", "test_infeasible_reason", "route", "reason")


class GateError(ValueError):
    pass


class DecisionError(GateError):
    """Malformed decisions stop the run even when the surrounding verdict could be retried."""


def review_letter(role: str) -> str | None:
    if role in ROLE_LETTER:
        return ROLE_LETTER[role]
    if role.startswith("accuracy_reviewer"):
        return "A"
    if role.startswith("cold_reviewer"):
        return "C"
    return None


def is_review_role(role: str) -> bool:
    return review_letter(role) is not None


def extract_json(text: str) -> dict:
    """Pull the JSON object out of a model reply (fenced or bare). Empty/truncated -> GateError."""
    if not text or not text.strip():
        raise GateError("empty output")
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S) or re.search(r"(\{.*\})", text, re.S)
    if not m:
        raise GateError("no JSON object")
    try:
        d = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        raise GateError(f"invalid JSON: {e}") from None
    if not isinstance(d, dict):
        raise GateError("JSON is not an object")
    return d


def _need(obj: dict, keys, where: str):
    if not isinstance(obj, dict):
        raise GateError(f"{where}: expected an object")
    miss = [k for k in keys if k not in obj]
    if miss:
        raise GateError(f"{where}: missing {miss}")


def _text(value, field, *, allow_empty=False):
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise GateError(f"{field}: expected {'text' if allow_empty else 'non-empty text'}")


def _checks(checks):
    if not isinstance(checks, list):
        raise GateError("checks must be a list")
    for i, check in enumerate(checks, 1):
        label = f"check {i}"
        _need(check, ("kind", "what"), label)
        if check["kind"] not in ("source", "test", "memory"):
            raise GateError(f"{label}: unknown kind {check['kind']!r}")
        _text(check["what"], f"{label} what")
        _text(check.get("where", ""), f"{label} where", allow_empty=check["kind"] == "memory")
        if "result" in check:
            _text(check["result"], f"{label} result", allow_empty=True)


def validate_decision(d: dict) -> dict:
    _need(d, DECISION_FIELDS, "decision")
    if not isinstance(d["id"], str) or not re.fullmatch(r"D-\S+-[0-9]+", d["id"]):
        raise GateError("decision id must be D-<seat>-<n>")
    for field in ("by", "matter", "intent", "test_infeasible_reason", "reason"):
        _text(d[field], field, allow_empty=field in ("intent", "test_infeasible_reason"))
    for field in ("could_issue_up", "material_uncertainty"):
        if not isinstance(d[field], bool):
            raise GateError(f"{field} must be boolean")
    for field, values in (("authority", ("inside", "outside")), ("importance", ("low", "high")),
                          ("route", ("proceed", "issue_up"))):
        if d[field] not in values:
            raise GateError(f"bad decision {field}: {d[field]!r}")
    _checks(d["checks"])
    return {field: d[field] for field in DECISION_FIELDS}


def validate_decisions(records) -> list:
    if not isinstance(records, list):
        raise DecisionError("decisions must be a list")
    result = []
    for index, record in enumerate(records, 1):
        try:
            result.append(validate_decision(record))
        except GateError as e:
            raise DecisionError(f"decision {index}: {e}") from e
    return result


def route_decision(d: dict, *, can_check: bool) -> dict:
    d = validate_decision(d)
    kinds = {c["kind"] for c in d["checks"]}
    if d["authority"] == "outside":
        route, why = "issue_up", "outside the seat's authority"
    elif d["material_uncertainty"]:
        route, why = "issue_up", "material uncertainty remains"
    elif not d["intent"].strip():
        route, why = "issue_up", "no stated intent covers the matter"
    elif not kinds:
        route, why = "issue_up", "no evidence was supplied"
    elif kinds == {"memory"}:
        if can_check:
            route, why = "source_check", "memory locates the source; a source check is needed"
        else:
            route, why = "issue_up", "memory-only evidence and nobody can check"
    elif d["importance"] == "high" and (
        "source" not in kinds or ("test" not in kinds and not d["test_infeasible_reason"].strip())
    ):
        route = "source_check" if can_check else "issue_up"
        why = "an important decision needs a source and a practical test or a reason the test is infeasible"
        if not can_check:
            why += "; nobody can check"
    else:
        route, why = "proceed", "within authority and stated intent with sufficient evidence"
    defect = None
    if (d["route"], route) == ("proceed", "issue_up"):
        defect = "missed issue-up"
    elif (d["route"], route) == ("issue_up", "proceed"):
        defect = "unnecessary issue-up"
    return {"code_route": route, "defect": defect, "why": why}


def validate_source_check(d: dict, record: dict) -> dict:
    _need(d, ("id", "confirmed", "checks", "reason"), "source check")
    if d["id"] != record["id"]:
        raise GateError("source check id differs from decision id")
    if not isinstance(d["confirmed"], bool):
        raise GateError("confirmed must be boolean")
    _text(d["reason"], "source check reason")
    _checks(d["checks"])
    if d["confirmed"]:
        if not any(c["kind"] == "source" for c in d["checks"]):
            raise GateError("confirmation needs a source check with a location")
        combined = {**record, "checks": [*record["checks"], *d["checks"]]}
        routed = route_decision(combined, can_check=False)
        if routed["code_route"] != "proceed":
            raise GateError(f"confirmation lacks the required evidence: {routed['why']}")
    return {key: d[key] for key in ("id", "confirmed", "checks", "reason")}


def validate_review(d: dict, *, role: str, seat: str) -> dict:
    _need(d, ["role", "seat", "model", "artifact_version", "verdict", "issues"], "review")
    if d["role"] != role:
        raise GateError(f"review role {d['role']!r} != dispatched role {role!r}")
    if d["verdict"] not in ("approve", "revise"):
        raise GateError(f"bad verdict {d['verdict']!r}")
    if not isinstance(d["issues"], list):
        raise GateError("issues must be a list")
    letter = review_letter(role)
    if letter is None:
        raise GateError(f"unknown review role {role!r}")
    prefix = f"{letter}-{seat}-"
    for i in d["issues"]:
        _need(i, ["id", "location", "problem", "evidence", "fix", "severity", "fixable_in_loop"], "review issue")
        if not isinstance(i["id"], str) or not i["id"].startswith(prefix):
            raise GateError(f"issue id {i['id']!r} must start with {prefix!r}")
        if i["severity"] not in SEVERITIES:
            raise GateError(f"issue {i['id']}: bad severity {i['severity']!r}")
        if not isinstance(i["fixable_in_loop"], bool):
            raise GateError(f"issue {i['id']}: fixable_in_loop must be boolean")
    return d


def check_unique_ids(reviews: list, verdict: dict | None = None):
    ids = [i["id"] for r in reviews for i in r["issues"]]
    if verdict:
        ids += [i["id"] for i in verdict.get("judge_items", [])]
    dup = sorted({x for x in ids if ids.count(x) > 1})
    if dup:
        raise GateError(f"duplicate issue ids: {dup}")


def validate_verdict(d: dict, reviews: list, *, run_round=None, seats=None) -> dict:
    """Judge verdict: schema, decisions, fixable rule, coverage and run-wide suitability."""
    _need(d, ["artifact_version", "plan_assessment", "process_assessment", "output_assessment",
              "items", "improvements", "improvement_necessary"], "verdict")
    if "decisions" in d:
        d["decisions"] = validate_decisions(d["decisions"])
    rulings = d.get("seat_rulings", [])
    if not isinstance(rulings, list):
        raise GateError("seat_rulings must be a list")
    if rulings and (not isinstance(run_round, int) or run_round < 10):
        raise GateError(f"seat ruling before round 10 (run-wide round {run_round})")
    for ruling in rulings:
        _need(ruling, ("seat", "role", "unsuitable", "reason"), "seat ruling")
        for field in ("seat", "role", "reason"):
            _text(ruling[field], f"seat ruling {field}")
        if ruling["unsuitable"] is not True:
            raise GateError("seat ruling requires unsuitable=true")
        if seats is not None and seats.get(ruling["seat"]) != ruling["role"]:
            raise GateError(f"seat ruling: {ruling['seat']!r} is not assigned to {ruling['role']!r}")
    if d["improvement_necessary"] not in ("yes", "no"):
        raise GateError("improvement_necessary must be 'yes' or 'no'")
    for key in ("items", "improvements", "judge_items"):
        if not isinstance(d.get(key, []), list):
            raise GateError(f"{key} must be a list")
    review_items = {i["id"]: i for r in reviews for i in r["issues"]}
    judge_items = d.get("judge_items", [])
    for j in judge_items:
        _need(j, ["id", "location", "problem", "fix", "severity", "fixable_in_loop"], "judge item")
        if not isinstance(j["id"], str) or not re.fullmatch(r"J-\d+", j["id"]):
            raise GateError(f"judge item id {j['id']!r} must be J-<n>")
    check_unique_ids(reviews, d)
    decided = set()
    driving = set()
    for it in d["items"]:
        _need(it, ["id", "decision", "reason"], "item")
        if it["decision"] not in ("improve", "keep", "reject"):
            raise GateError(f"item {it['id']}: bad decision {it['decision']!r}")
        if not isinstance(it["id"], str) or it["id"] not in review_items:
            raise GateError(f"item {it['id']} is not an issue of this round")
        decided.add(it["id"])
        fixable = review_items[it["id"]]["fixable_in_loop"]
        ov = it.get("fixable_override")
        if ov is not None:
            if not isinstance(ov, bool) or not it.get("reason"):
                raise GateError(f"item {it['id']}: fixable_override needs a boolean and a reason")
            fixable = ov
        if it["decision"] == "improve":
            if not fixable:
                raise GateError(f"item {it['id']}: improve on a non-fixable item")
            driving.add(it["id"])
    undecided = sorted(set(review_items) - decided)
    if undecided:
        raise GateError(f"review items without a decision: {undecided}")
    driving |= {j["id"] for j in judge_items if j["fixable_in_loop"]}
    covered = set()
    for e in d["improvements"]:
        m = re.match(r"\s*\[([^\]]+)\]", e) if isinstance(e, str) else None
        if not m:
            raise GateError(f"improvements entry without item id(s): {str(e)[:60]!r}")
        ids = {x.strip() for x in m.group(1).split(",")}
        bad = ids - driving
        if bad:
            raise GateError(f"improvements entry references non-driving id(s): {sorted(bad)}")
        covered |= ids
    if driving - covered:
        raise GateError(f"driving items missing from improvements: {sorted(driving - covered)}")
    if (d["improvement_necessary"] == "yes") != bool(driving):
        raise GateError(f"inconsistent verdict: improvement_necessary={d['improvement_necessary']} with {len(driving)} driving item(s)")
    d["_driving"] = sorted(driving)
    return d


def validate_agreement(d: dict, *, decision_type: str) -> dict:
    if decision_type not in DECISION_TYPES:
        raise GateError(f"unknown decision type {decision_type!r}; accepted: {', '.join(DECISION_TYPES)} "
                        "(a milestone gate key such as milestone_m1 is not a type)")
    _need(d, ["type", "proposal", "role", "model", "agree", "reasons"], "agreement")
    if d["type"] != decision_type:
        raise GateError(f"agreement type {d['type']!r} != {decision_type!r}")
    p = d.get("proposal") or {}
    if not isinstance(p, dict) or p.get("by") != "orchestrator" or not p.get("action"):
        raise GateError("agreement without an orchestrator proposal is invalid")
    if not isinstance(d["agree"], bool):
        raise GateError("agree must be boolean")
    if d["role"] != "judge":
        raise GateError("only the judge gives agreement")
    return d


def validate_qa(d: dict, *, functions: list, artifact_text: str) -> dict:
    """Validate one advisory reading in planned-function order."""
    _need(d, ("role", "results"), "qa")
    rows = d["results"]
    if d["role"] != "qa_qc" or not isinstance(rows, list) or len(rows) != len(functions):
        raise GateError("qa: expected one result per planned function from qa_qc")
    artifact = " ".join((artifact_text or "").split())
    for index, row in enumerate(rows, 1):
        label = f"qa Q{index}"
        _need(row, ("id", "result", "evidence"), label)
        if row["id"] != f"Q{index}":
            raise GateError(f"{label}: expected the planned function ID in order")
        if row["result"] not in ("pass", "fail"):
            raise GateError(f"{label}: bad result")
        _text(row["evidence"], f"{label} evidence", allow_empty=True)
        if row["result"] == "fail" or "kind" in row:
            if row.get("kind") not in ("real", "cosmetic"):
                raise GateError(f"{label}: kind must be real or cosmetic")
        if row["result"] == "fail":
            _text(row.get("note"), f"{label} note")
        else:
            quote = " ".join(row["evidence"].split())
            if not quote or quote not in artifact:
                raise GateError(f"{label}: pass evidence is not a verbatim quote from the artifact")
    return d


def validate_qa_fix_acceptance(d: dict, fix_reviews: list) -> dict:
    _need(d, ["accept", "reasons"], "qa_fix_acceptance")
    if not isinstance(d["accept"], bool):
        raise GateError("accept must be boolean")
    if d["accept"]:
        for r in fix_reviews:
            if r["verdict"] != "approve" and any(i["severity"] != "minor" for i in r["issues"]):
                raise GateError("accept=true requires every fix review to approve or raise only minor issues")
    return d
