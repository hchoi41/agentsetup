"""Regression tests for the artifact, producer and tools assigned to a review."""
import json
from subprocess import CompletedProcess

import pytest

from tikitaka import preflight, prompts, seats
from tikitaka.config import Role, validate_job
from tikitaka.engine import Engine


@pytest.mark.parametrize(("phase", "version", "stale", "status"), [
    ("m1", "v1", "v0", "escalated"), ("qafix", "v2", "v1", "finished"),
])
def test_stale_review_retried(job_raw, tmp_path, scenario, phase, version, stale, status):
    job_raw.update(qa_fix=True, structured_output=True)
    scenario(review_rounds_with_issue=0, qa_fail_first=True,
             review_overrides={version: {"artifact_version": stale}})
    run = tmp_path / "run"
    assert Engine(validate_job(job_raw), run).run() == status
    digest = json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))
    assert digest["final_version"] == "v1"
    assert len(list((run / "calls").glob(f"{phase}_r1_accuracy_reviewer_*_acc.prompt.md"))) == 3
    assert not (run / f"reviews/{phase}_r1_accuracy_reviewer_acc.json").exists()
    assert f"review artifact_version {stale!r} != dispatched version {version!r}" in digest["process"]
    if phase == "qafix":
        assert digest["qa_fix"] == {"status": "not accepted", "reason": "incomplete accuracy review set"}
        assert not list((run / "calls").glob("qafix_acceptance*"))
    else:
        assert not list((run / "calls").glob("m1_r1_judge_*"))


def test_duplicate_fix_issue_ids_block_acceptance(job_raw, tmp_path, scenario):
    job_raw["qa_fix"] = True
    issue = {"id": "A-acc-1", "location": "header", "problem": "typo", "evidence": "teh",
             "fix": "the", "severity": "minor", "fixable_in_loop": True}
    scenario(review_rounds_with_issue=0, qa_fail_first=True,
             review_overrides={"v2": {"verdict": "revise", "issues": [issue, {**issue, "location": "footer"}]}})
    run = tmp_path / "run"
    assert Engine(validate_job(job_raw), run).run() == "finished"
    digest = json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))
    assert digest["qa_fix"] == {"status": "not accepted", "reason": "duplicate issue ids: ['A-acc-1']"}
    assert digest["final_version"] == "v1" and not (run / "artifacts/v2_a.md").exists()
    assert not list((run / "calls").glob("qafix_acceptance*"))


@pytest.mark.parametrize("tool", ["Agent", "Workflow"])
def test_wrong_sole_producer_retries(job_raw, tmp_path, tool):
    name = "accuracy_reviewer"
    job_raw["roles"][name].update(cli="claude", model="assigned", ultracode=True, tools=[tool])
    attempts = []

    def dispatch(role, prompt, *, out_prefix, **kwargs):
        attempts.append(out_prefix)
        first = len(attempts) == 1
        usage = {role.model: {"outputTokens": 0 if first else 7}, "other": {"outputTokens": 7 if first else 0}}
        out_prefix.parent.mkdir(parents=True, exist_ok=True)
        seats._tool_log(out_prefix, role, [], {"modelUsage": usage})
        reply = {"role": role.name, "seat": role.seat, "model": role.model,
                 "artifact_version": "v1", "verdict": "approve", "issues": []}
        return seats.SeatResult(json.dumps(reply), 0)

    engine = Engine(validate_job(job_raw), tmp_path / "run", dispatch=dispatch)
    review = engine._review_one(name, "draft", "m1", 1, version="v1")
    assert review["verdict"] == "approve"
    assert len(attempts) == 2
    process = (engine.log.dir / "process.md").read_text(encoding="utf-8")
    assert "gate REJECT review accuracy_reviewer/acc attempt 1: output from model 'other'; assigned model is 'assigned'" in process


@pytest.mark.parametrize("read_tools", [["Grep"], []])
def test_workflow_directory_sentence_uses_assigned_tools(tmp_path, monkeypatch, read_tools):
    tools = ["Workflow", *read_tools]
    role = Role("accuracy_reviewer", "reader", "claude", extra={
        "ultracode": True, "tools": tools, "read_dirs": [str(tmp_path)],
    })
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)
    prefix = tmp_path / "review"

    def capture(argv, **kwargs):
        for flag in ("--tools", "--allowedTools"):
            start = argv.index(flag) + 1
            assert argv[start:start + len(tools)] == tools
            assert argv[start + len(tools)].startswith("--")
        actual = kwargs["input"]
        assert actual == prefix.with_suffix(".prompt.md").read_text(encoding="utf-8")
        assert actual.count("ultracode\n\n") == 1 and actual.endswith("check")
        assert "Read" not in actual and "Glob" not in actual
        if read_tools:
            assert "Agents may also read any directory granted to this seat with Grep." in actual
        else:
            assert "directory granted" not in actual
        return CompletedProcess(argv, 0, stdout='{"result":"ok"}', stderr="")

    monkeypatch.setattr(seats.subprocess, "run", capture)
    seats.run_seat(role, prompts.ULTRACODE_PREFIX + "check", out_prefix=prefix, env={})
