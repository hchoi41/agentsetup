"""Commander's intent, run-wide suitability, hand conduction and follow-on runs."""
import json
import re
from pathlib import Path

import pytest
from conftest import FAKE, role

from tikitaka import gates, prompts
from tikitaka.__main__ import main
from tikitaka.config import validate_job
from tikitaka.engine import Engine, Escalation


SOURCE = {"kind": "source", "what": "required function name", "where": "spec.md", "result": "FUNCTION-ALPHA"}
TEST = {"kind": "test", "what": "verify the function", "where": "test_alpha", "result": "pass"}
MEMORY = {"kind": "memory", "what": "recall the requirement", "where": "spec.md", "result": "needs checking"}
RULING = {"seat": "acc", "role": "accuracy_reviewer", "unsuitable": True, "reason": "Repeated inaccurate findings."}


def decision(**changes):
    return {"id": "D-bld-1", "by": "builder", "matter": "Use the specified function name.",
            "could_issue_up": True, "authority": "inside", "intent": "write the artifact",
            "importance": "low", "material_uncertainty": False, "checks": [SOURCE],
            "test_infeasible_reason": "", "route": "proceed", "reason": "The specification names it.", **changes}


def read(directory, file):
    return json.loads((directory / file).read_text(encoding="utf-8"))


def text(directory, file):
    return (directory / file).read_text(encoding="utf-8")


def run_job(raw, directory, **kw):
    return Engine(validate_job(raw), directory, **kw).run()


def snapshot(directory):
    return {p.relative_to(directory): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in directory.rglob("*")}


@pytest.mark.parametrize(("fields", "checker", "route", "defect"), [
    ({}, False, "proceed", None),
    ({"route": "issue_up"}, False, "proceed", "unnecessary issue-up"),
    ({"authority": "outside"}, True, "issue_up", "missed issue-up"),
    ({"material_uncertainty": True, "route": "issue_up"}, True, "issue_up", None),
    ({"intent": " "}, True, "issue_up", "missed issue-up"),
    ({"checks": []}, True, "issue_up", "missed issue-up"),
    ({"checks": [MEMORY]}, True, "source_check", None),
    ({"checks": [MEMORY]}, False, "issue_up", "missed issue-up"),
    ({"importance": "high"}, True, "source_check", None),
    ({"importance": "high"}, False, "issue_up", "missed issue-up"),
    ({"importance": "high", "checks": [TEST]}, True, "source_check", None),
    ({"importance": "high", "checks": [SOURCE, TEST]}, False, "proceed", None),
    ({"importance": "high", "test_infeasible_reason": "No test fixture exists."}, False, "proceed", None),
])
def test_code_routes_valid_decisions(fields, checker, route, defect):
    record = decision(**fields)
    assert gates.validate_decision(record) == record
    result = gates.route_decision(record, can_check=checker)
    assert (result["code_route"], result["defect"]) == (route, defect)
    assert result["why"]


@pytest.mark.parametrize("change", [
    {"id": "D-acc"}, {"id": "D--1"}, {"id": 1}, {"authority": "maybe"}, {"importance": "critical"},
    {"material_uncertainty": 1}, {"could_issue_up": "yes"}, {"route": "source_check"}, {"checks": {}},
    {"checks": [None]}, {"checks": [{"kind": "memory"}]}, {"checks": [{"what": "missing kind"}]},
    {"checks": [{**SOURCE, "kind": "guess"}]}, {"checks": [{**SOURCE, "where": " "}]},
    {"checks": [{**TEST, "where": ""}]}, {"intent": None},
])
def test_malformed_decision(change):
    with pytest.raises(gates.GateError):
        gates.validate_decision(decision(**change))


def test_every_decision_field_is_required():
    for key in decision():
        record = decision()
        del record[key]
        with pytest.raises(gates.GateError):
            gates.validate_decision(record)


@pytest.mark.parametrize("changes", [
    {"id": "D-other-1"}, {"confirmed": 1}, {"checks": []}, {"checks": [MEMORY]},
    {"checks": [{**SOURCE, "where": ""}]}, {"checks": [None]},
])
def test_source_confirmation_gate(changes):
    reply = {"id": "D-bld-1", "confirmed": True, "checks": [SOURCE], "reason": "found it", **changes}
    with pytest.raises(gates.GateError):
        gates.validate_source_check(reply, decision(checks=[MEMORY]))


def test_important_confirmation_requires_the_missing_test():
    record = decision(importance="high")
    reply = {"id": record["id"], "confirmed": True, "checks": [SOURCE], "reason": "confirmed"}
    with pytest.raises(gates.GateError):
        gates.validate_source_check(reply, record)
    assert gates.validate_source_check({**reply, "checks": [SOURCE, TEST]}, record)["confirmed"]


def test_unknown_agreement_type_and_mismatched_reply():
    reply = {"type": "milestone_m1", "proposal": {"by": "orchestrator", "action": "approve"},
             "role": "judge", "model": "model-alpha", "agree": True, "reasons": "done"}
    with pytest.raises(gates.GateError) as error:
        gates.validate_agreement(reply, decision_type="milestone_m1")
    assert str(error.value) == ("unknown decision type 'milestone_m1'; accepted: plan_approval, milestone, "
                                "qa_failure_handling, finish (a milestone gate key such as milestone_m1 is not a type)")
    with pytest.raises(gates.GateError, match="agreement type 'milestone_m1' != 'milestone'"):
        gates.validate_agreement(reply, decision_type="milestone")


@pytest.mark.parametrize(("fields", "status", "route", "defect"), [
    ({}, "finished", "proceed", None),
    ({"route": "issue_up"}, "finished", "proceed", "unnecessary issue-up"),
    ({"authority": "outside"}, "escalated", "issue_up", "missed issue-up"),
])
def test_builder_decisions_stop_or_continue_by_code(job_raw, tmp_path, scenario, fields, status, route, defect):
    directory = tmp_path / "run"
    job_raw["roles"]["auditor"] = {"seat": "aud", "cli": "internal"}
    job_raw["intent"] = "Use the function named in the specification."
    record = decision(intent=job_raw["intent"], **fields)
    scenario(review_rounds_with_issue=0, builder_decisions=[record])
    assert run_job(job_raw, directory) == status
    entry, = read(directory, "decisions.json")
    assert (entry["code_route"], entry["defect"], entry["milestone"], entry["round"]) == (route, defect, "m1", 1)
    assert entry["t"] and entry["checks"] == [SOURCE]
    audit = text(directory, "AUDIT.md")
    for part in ("Decide-and-go's and issue-ups", record["id"], SOURCE["what"], SOURCE["where"], defect or "none"):
        assert part in audit
    digest = read(directory, "audit_digest.json")
    assert digest["decisions"] == [entry]
    assert digest["counts"] == {"decide_and_go": int(route == "proceed"), "issue_ups": int(route == "issue_up"),
                                "defects": int(defect is not None)}
    assert "required function name @ spec.md" in text(directory, "process.md")
    build = text(directory, "calls/m1_r1_build_bld.prompt.md")
    assert job_raw["intent"] in build and prompts.INTENT_RULE in build and "Source checker available: no" in build
    if route == "issue_up":
        issue, = read(directory, "issue_ups.json")
        assert (issue["kind"], issue["id"], issue["defect"]) == ("issue_up", record["id"], defect)
        assert f"issue up: {record['matter']}" in text(directory, "ESCALATION.md")
        assert [c["role"] for c in read(directory, "tokens.json")] == ["judge", "builder"]
    else:
        judge = text(directory, "calls/m1_r1_judge_0_jdg.prompt.md")
        assert prompts.INTENT_RULE in judge and job_raw["intent"] in judge
        reviewer = text(directory, "calls/m1_r1_cold_reviewer_0_cold.prompt.md")
        assert "An unnecessary issue-up is a defect" in reviewer
        assert "Wizard-of-Oz" not in reviewer and job_raw["intent"] not in reviewer


@pytest.mark.parametrize(("mode", "status", "calls"), [
    ("confirm", "finished", 1), ("decline", "escalated", 1),
    ("invalid", "escalated", 3), ("absent", "escalated", 0),
])
def test_memory_source_check(job_raw, tmp_path, scenario, mode, status, calls):
    directory = tmp_path / "run"
    if mode != "absent":
        job_raw["roles"]["source_checker"] = role("src")
    confirmation = {"id": "D-bld-1", "confirmed": mode == "confirm",
                    "checks": [SOURCE] if mode == "confirm" else [], "reason": "observed" if mode == "confirm" else "unavailable"}
    scenario(builder_decisions=[decision(checks=[MEMORY])], review_rounds_with_issue=0,
             source_reply="broken" if mode == "invalid" else confirmation)
    assert run_job(job_raw, directory) == status
    assert sum(c["role"] == "source_checker" for c in read(directory, "tokens.json")) == calls
    entry, = read(directory, "decisions.json")
    if mode == "confirm":
        assert (entry["source_checked_by"], entry["checks"], entry["code_route"]) == ("src", [MEMORY, SOURCE], "proceed")
        assert entry["initial_code_route"] == "source_check" and entry["defect"] is None
    else:
        assert entry["code_route"] == "issue_up"
        assert read(directory, "issue_ups.json")[0]["id"] == entry["id"]
        assert not list((directory / "reviews").glob("*.json"))
        if mode == "absent":
            assert "nobody can check" in entry["why"] and "nobody can check" in text(directory, "ESCALATION.md")


@pytest.mark.parametrize("origin", ["builder_decisions", "judge_decisions"])
def test_invalid_decisions_escalate_immediately(job_raw, tmp_path, scenario, origin):
    scenario(review_rounds_with_issue=0, **{origin: [{"id": "broken"}]})
    directory = tmp_path / "run"
    assert run_job(job_raw, directory) == "escalated"
    assert "invalid decision record:" in text(directory, "ESCALATION.md")
    assert read(directory, "decisions.json") == []
    assert not list((directory / "verdicts").glob("*.json"))
    if origin == "judge_decisions":
        assert len(list((directory / "calls").glob("m1_r1_judge_*.prompt.md"))) == 1


def test_judge_decisions_processed_in_order_until_issue_up(job_raw, tmp_path, scenario):
    records = [decision(by="judge", id=f"D-jdg-{n}") for n in (1, 2, 3)]
    records[1]["material_uncertainty"] = True
    scenario(review_rounds_with_issue=0, judge_decisions=records)
    directory = tmp_path / "run"
    assert run_job(job_raw, directory) == "escalated"
    assert [d["id"] for d in read(directory, "decisions.json")] == ["D-jdg-1", "D-jdg-2"]
    assert not (directory / "agreements/milestone_m1_seq1.json").exists()


def test_decision_cli_appends_and_reports_all_routes(tmp_path, capsys):
    directory = tmp_path / "hand"
    directory.mkdir()
    process = directory / "process.md"
    process.write_bytes(b"earlier line\r\nanother line")
    path = tmp_path / "record.json"
    args = ["decision", "--run", str(directory), "--record", str(path)]
    cases = [(decision(), [], 0, "proceed", None),
             (decision(id="D-bld-2", authority="outside"), [], 3, "issue_up", "missed issue-up"),
             (decision(id="D-bld-3", checks=[MEMORY]), ["--can-check"], 4, "source_check", None)]
    for record, flags, rc, route, defect in cases:
        path.write_text(json.dumps(record), encoding="utf-8")
        assert main(args + flags) == rc
        expected = gates.route_decision(record, can_check=bool(flags))
        assert capsys.readouterr().out.splitlines() == [f"{route} (defect: {defect or 'none'}): {expected['why']}"]
    lines = process.read_bytes().decode("utf-8").splitlines()
    assert lines[:2] == ["earlier line", "another line"]
    assert len(lines) == 5
    assert all(re.match(r"^- \d{4}-\d\d-\d\d \d\d:\d\d:\d\d decision D-bld-", line) for line in lines[2:])
    assert [d["code_route"] for d in read(directory, "decisions.json")] == ["proceed", "issue_up", "source_check"]
    issue, = read(directory, "issue_ups.json")
    assert (issue["kind"], issue["id"]) == ("issue_up", "D-bld-2")
    before = snapshot(directory)
    for invalid in ("{", "{}", "null"):
        path.write_text(invalid, encoding="utf-8")
        assert main(args) == 2
        assert "invalid decision record:" in capsys.readouterr().out
    assert snapshot(directory) == before


def verdict(rulings):
    return {"artifact_version": "v1", "plan_assessment": "ok", "process_assessment": "ok",
            "output_assessment": "ok", "items": [], "improvements": [], "improvement_necessary": "no",
            "seat_rulings": rulings}


def test_seat_ruling_gate_round_and_assignment():
    seats = {"acc": "accuracy_reviewer"}
    for rnd in (None, 9):
        with pytest.raises(gates.GateError, match="seat ruling before round 10"):
            gates.validate_verdict(verdict([RULING]), [], run_round=rnd, seats=seats)
    for change in ({"seat": "absent"}, {"role": "judge"}, {"reason": " "}, {"unsuitable": 1}, {"unsuitable": False}):
        with pytest.raises(gates.GateError):
            gates.validate_verdict(verdict([{**RULING, **change}]), [], run_round=10, seats=seats)
    assert gates.validate_verdict(verdict([RULING]), [], run_round=10, seats=seats)["seat_rulings"] == [RULING]


def test_round_ten_without_ruling_continues(job_raw, tmp_path, scenario):
    job_raw["max_iterations"] = 11
    scenario(review_rounds_with_issue=10)
    directory = tmp_path / "run"
    assert run_job(job_raw, directory) == "finished"
    assert read(directory, "seat_rulings.json") == []
    assert read(directory, "verdicts/m1_r11_judge.json")["improvement_necessary"] == "no"


def test_run_wide_ruling_and_follow_on_reassignment(job_raw, tmp_path, scenario):
    # Local round 5 in m2 is run-wide round 10. v10 and r10 must sort after v9 and r9.
    job_raw.update(max_iterations=5, milestones=["first", "second"])
    scenario(review_rounds_with_issue=10, rulings_by_round={"10": [RULING]}, builder_decisions=[decision()])
    earlier = tmp_path / "earlier"
    assert run_job(job_raw, earlier) == "escalated"
    ruling, = read(earlier, "seat_rulings.json")
    assert ruling == {**RULING, "run_round": 10, "milestone": "m2", "t": ruling["t"]}
    issue, = read(earlier, "issue_ups.json")
    assert (issue["kind"], issue["seat"], issue["round"]) == ("seat_ruling", "acc", 5)
    assert "issue up: judge ruled seat acc (accuracy_reviewer) unsuitable at round 10:" in text(earlier, "ESCALATION.md")
    assert read(earlier, "tokens.json")[-1]["role"] == "judge"
    assert "Run-wide round: 10." in text(earlier, "calls/m2_r5_judge_0_jdg.prompt.md")
    before = snapshot(earlier)

    job_raw["roles"]["accuracy_reviewer"].update(seat="renamed", effort="low")
    refused = tmp_path / "refused"
    assert run_job(job_raw, refused, follow_on=earlier) == "escalated"
    assert "assigned again" in text(refused, "ESCALATION.md")
    assert not (refused / "calls").exists()

    # A different physical script is a reassignment even with the same model.
    replacement = tmp_path / "another_seat.py"
    replacement.write_bytes(FAKE.read_bytes())
    job_raw["roles"]["accuracy_reviewer"]["script"] = str(replacement)
    job_raw.update(max_iterations=1, milestones=[])
    scenario(review_rounds_with_issue=0)
    directory = tmp_path / "next"
    config = tmp_path / "job.json"
    config.write_text(json.dumps(job_raw), encoding="utf-8")
    assert main(["run", "--config", str(config), "--run-dir", str(directory), "--follow-on", str(earlier)]) == 0
    manifest = read(directory, "follow_on.json")
    assert manifest["predecessor"] == str(earlier.resolve())
    assert manifest["predecessor_status"] == "escalated" and RULING["reason"] in manifest["reason"]
    carried = manifest["carried"]
    assert carried["artifact_version"] == "v10" and Path(carried["artifact"]) == earlier / "artifacts/v10_a.md"
    assert carried["seat_rulings"] == [ruling] and carried["issue_ups"] == [issue] and carried["decisions_n"] == 1
    assert carried["improvements"] == read(earlier, "verdicts/m2_r5_judge.json")["improvements"]
    assert "## Follow-on" in text(directory, "plan.md")
    assert "D-bld-1" in text(directory, "plan.md")
    prompt = text(directory, "calls/m1_r1_build_bld.prompt.md")
    assert text(earlier, "artifacts/v10_a.md") in prompt and carried["improvements"][0] in prompt
    assert (directory / "artifacts/v1_a.md").exists() and not (directory / "artifacts/v2_a.md").exists()
    assert snapshot(earlier) == before


def preset(settings_root, roles):
    settings_root.mkdir(exist_ok=True)
    (settings_root / "agents.txt").write_text(f"worker | fake | {FAKE}\n", encoding="utf-8")
    folder = settings_root / "presets"
    folder.mkdir(exist_ok=True)
    (folder / "preset-1.txt").write_text("\n".join(f"{r} | worker | model-alpha | high" for r in roles), encoding="utf-8")


@pytest.mark.parametrize(("missing", "reason"), [
    ("builder", "blocked: builder not assigned"), ("cold_reviewer", "blocked: no reviewer assigned"),
])
def test_follow_on_carries_preset_block(job_raw, settings_root, tmp_path, scenario, missing, reason):
    roles = ["builder", "cold_reviewer", "judge", "qa_qc"]
    preset(settings_root, [r for r in roles if r != missing])
    job_raw["preset"] = "preset-1"
    scenario(review_rounds_with_issue=0)
    earlier, next_run = tmp_path / "blocked", tmp_path / "next"
    assert run_job(job_raw, earlier) == "escalated"
    before = snapshot(earlier)
    issue, = read(earlier, "issue_ups.json")
    assert issue["reason"] == reason and issue["kind"] == "blocked"
    preset(settings_root, roles)
    assert run_job(job_raw, next_run, follow_on=earlier) == "finished"
    manifest = read(next_run, "follow_on.json")
    assert manifest["reason"] == reason and manifest["carried"]["issue_ups"] == [issue]
    assert manifest["carried"]["artifact"] is None
    assert snapshot(earlier) == before


def test_follow_on_without_work_list_and_with_empty_builder(job_raw, settings_root, tmp_path, scenario):
    earlier = tmp_path / "earlier"
    scenario(review_rounds_with_issue=0, builder_decisions=[decision(authority="outside")])
    assert run_job(job_raw, earlier) == "escalated"
    before = snapshot(earlier)
    scenario(review_rounds_with_issue=0)
    with_builder = tmp_path / "with-builder"
    assert run_job(job_raw, with_builder, follow_on=earlier) == "finished"
    prompt = text(with_builder, "calls/m1_r1_build_bld.prompt.md")
    assert "Revise only what the follow-on reason requires" in prompt and text(earlier, "artifacts/v1_a.md") in prompt
    preset(settings_root, ["cold_reviewer", "judge", "qa_qc"])
    job_raw["preset"] = "preset-1"
    empty = tmp_path / "empty-builder"
    assert run_job(job_raw, empty, follow_on=earlier) == "finished"
    assert (empty / "artifacts/v1_a.md").read_bytes() == (earlier / "artifacts/v1_a.md").read_bytes()
    assert all(c["role"] != "builder" for c in read(empty, "tokens.json"))
    assert snapshot(earlier) == before


def test_locked_predecessor_and_overlapping_output(job_raw, tmp_path):
    prior = tmp_path / "running"
    prior.mkdir()
    (prior / "run.lock").write_text("123", encoding="utf-8")
    before = snapshot(prior)
    directory = tmp_path / "new"
    assert run_job(job_raw, directory, follow_on=prior) == "escalated"
    assert "run.lock" in text(directory, "ESCALATION.md") and not (directory / "calls").exists()
    for dest in (prior, prior / "nested"):
        with pytest.raises(Escalation, match="separate"):
            Engine(validate_job(job_raw), dest, follow_on=prior)
    assert snapshot(prior) == before
