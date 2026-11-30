"""Vendor response shapes. The gates validate the returned values in the context of the run."""
from __future__ import annotations

from .gates import SEVERITIES


def _object(**properties):
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _array(items, **bounds):
    return {"type": "array", "items": items, **bounds}


def _string(*values):
    schema = {"type": "string"}
    if values:
        schema["enum"] = list(values)
    return schema


def _fixed(value):
    return {"type": "string", "const": value}


def _boolean():
    return {"type": "boolean"}


def _check():
    return _object(kind=_string("source", "test", "memory"), what=_string(),
                   where=_string(), result=_string())


def _decision():
    return _object(
        id=_string(), by=_string(), matter=_string(), could_issue_up=_boolean(),
        authority=_string("inside", "outside"), intent=_string(), importance=_string("low", "high"),
        material_uncertainty=_boolean(), checks=_array(_check()), test_infeasible_reason=_string(),
        route=_string("proceed", "issue_up"), reason=_string(),
    )


def review(role: str, seat: str) -> dict:
    issue = _object(id=_string(), location=_string(), problem=_string(), evidence=_string(),
                    fix=_string(), severity=_string(*SEVERITIES), fixable_in_loop=_boolean())
    return {"title": "review", **_object(
        role=_fixed(role), seat=_fixed(seat), model=_string(), artifact_version=_string(),
        verdict=_string("approve", "revise"), issues=_array(issue),
    )}


def verdict() -> dict:
    item = _object(id=_string(), decision=_string("improve", "keep", "reject"), reason=_string(),
                   fixable_override={"type": ["boolean", "null"]})
    judge_item = _object(id=_string(), location=_string(), problem=_string(), fix=_string(),
                         severity=_string(*SEVERITIES), fixable_in_loop=_boolean())
    ruling = _object(seat=_string(), role=_string(), unsuitable={"type": "boolean", "const": True},
                     reason=_string())
    return {"title": "verdict", **_object(
        artifact_version=_string(), plan_assessment=_string(), process_assessment=_string(),
        output_assessment=_string(), items=_array(item), judge_items=_array(judge_item),
        improvements=_array(_string()), improvement_necessary=_string("yes", "no"),
        decisions=_array(_decision()), seat_rulings=_array(ruling),
    )}


def agreement(decision_type: str) -> dict:
    proposal = _object(by=_fixed("orchestrator"), action=_string(), reasons=_string())
    return {"title": "agreement", **_object(
        type=_fixed(decision_type), proposal=proposal, role=_fixed("judge"), model=_string(),
        agree=_boolean(), reasons=_string(),
    )}


def qa(function_count: int) -> dict:
    fields = {"id": {"type": "string", "pattern": "^Q[1-9][0-9]*$"}, "evidence": _string(), "note": _string()}
    # Each closed object requires all its properties, including on strict vendor routes.
    result = {"anyOf": [_object(**fields, result=_fixed("pass")),
                        _object(**fields, result=_string("pass", "fail"), kind=_string("real", "cosmetic"))]}
    return {"title": "qa", **_object(
        role=_fixed("qa_qc"), seat=_string(), artifact_version=_string(),
        results=_array(result, minItems=function_count, maxItems=function_count),
    )}


def qa_fix_acceptance() -> dict:
    return {"title": "qa_fix_acceptance", **_object(accept=_boolean(), reasons=_string(), model=_string())}


def source_check(decision_id: str) -> dict:
    return {"title": "source_check", **_object(
        id=_fixed(decision_id), confirmed=_boolean(), checks=_array(_check()), reason=_string(),
    )}
