"""Direct and preset jobs can finish without assigning the optional QA/QC role."""
import json

import pytest
from conftest import FAKE

from tikitaka.__main__ import main


NO_QC_NOTICE = "no QC role configured (qa_qc is optional): QA/QC stage not run"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_preset(settings_root, *extra_lines):
    folder = settings_root / "presets"
    folder.mkdir(parents=True)
    (settings_root / "agents.txt").write_text(f"worker | fake | {FAKE}\n", encoding="utf-8")
    lines = [f"{name} | worker | model-alpha | high" for name in ("builder", "cold_reviewer", "judge")]
    (folder / "preset-1.txt").write_text("\n".join([*lines, *extra_lines]) + "\n", encoding="utf-8")


def run_job(job_raw, run, *, follow_on=None):
    config = run.with_suffix(".json")
    config.write_text(json.dumps(job_raw), encoding="utf-8")
    args = ["run", "--config", str(config), "--run-dir", str(run)]
    if follow_on is not None:
        args.extend(["--follow-on", str(follow_on)])
    return main(args)


def assert_finished_without_qc(run, version):
    digest = read_json(run / "audit_digest.json")
    assert (digest["status"], digest["final_version"], digest["qa"]) == ("finished", version, "not configured")
    assert digest["issue_ups"] == []
    assert all(call["role"] != "qa_qc" for call in digest["tokens"])
    assert not (run / "qa.json").exists()
    assert not (run / "qa_rerun.json").exists()
    assert not (run / "verdicts/qafix_judge.json").exists()
    assert not list((run / "calls").glob("qa*"))
    assert not list((run / "calls").glob("agree_qa_failure_handling*"))
    process = (run / "process.md").read_text(encoding="utf-8")
    notice, = [line for line in process.splitlines() if "no QC role configured" in line]
    assert notice.endswith(NO_QC_NOTICE)


@pytest.mark.parametrize("assignment", ["direct", "preset-absent", "preset-empty", "preset-commented"])
def test_job_finishes_without_qc(job_raw, tmp_path, settings_root, scenario, assignment):
    if assignment == "direct":
        del job_raw["roles"]["qa_qc"]
        job_raw["roles"]["auditor"] = {"seat": "audit", "cli": "internal"}
    else:
        extra_lines = {
            "preset-absent": [],
            "preset-empty": ["qa_qc | | |"],
            "preset-commented": ["# qa_qc | worker | model-alpha | high"],
        }
        write_preset(settings_root, *extra_lines[assignment])
        job_raw["preset"] = "preset-1"

    job_raw["milestones"] = ["draft", "final"]
    scenario(review_rounds_with_issue=0, qa_fail_first=True)
    run = tmp_path / "run"
    assert run_job(job_raw, run) == 0
    assert_finished_without_qc(run, "v2")

    resolved = read_json(run / "roles_resolved.json")
    assert "qa_qc" not in resolved["roles"]
    if assignment in ("preset-absent", "preset-commented"):
        assert "qa_qc" not in resolved["preset_report"]["roles"]
    assert {p.name for p in (run / "agreements").glob("*.json")} == {
        "plan_approval_seq1.json", "milestone_m1_seq1.json", "milestone_m2_seq1.json", "finish_seq1.json",
    }

    process = (run / "process.md").read_text(encoding="utf-8")
    assert process.index("agreement milestone_m2: agree=True") < process.index(NO_QC_NOTICE)
    assert process.index(NO_QC_NOTICE) < process.index(" -> agree_finish_0:")
    audit = (run / "AUDIT.md").read_text(encoding="utf-8")
    assert audit.splitlines().count(NO_QC_NOTICE) == 1

    finish_prompt, = (run / "calls").glob("agree_finish_0_*.prompt.md")
    prompt = finish_prompt.read_text(encoding="utf-8")
    evidence = prompt.split("===== EVIDENCE =====\n", 1)[1]
    assert (run / "artifacts/v2_a.md").read_text(encoding="utf-8") in evidence
    assert NO_QC_NOTICE in evidence
    assert "QA/QC passed" not in prompt


@pytest.mark.parametrize("line", ["qa_qc | worker | model-alpha |", "qa_qc | worker | |"])
def test_partly_filled_qc_line_blocks_before_any_seat_call(job_raw, tmp_path, settings_root, scenario, capsys, line):
    write_preset(settings_root, line)
    job_raw["preset"] = "preset-1"
    seat_log = tmp_path / "seat-calls.jsonl"
    scenario(env_dump=str(seat_log))
    run = tmp_path / "run"

    assert run_job(job_raw, run) == 3
    issue, = read_json(run / "issue_ups.json")
    assert issue["kind"] == "blocked"
    reason = issue["reason"]
    assert "preset-1.txt line 4: partly filled line" in reason
    assert line in reason.splitlines()
    assert reason in capsys.readouterr().out
    assert not seat_log.exists()
    assert not list((run / "calls").glob("*"))


@pytest.mark.parametrize("configure_qc", [False, True], ids=["without-qc", "add-qc"])
def test_follow_on_uses_current_qc_assignment(job_raw, tmp_path, scenario, configure_qc):
    qc_role = job_raw["roles"].pop("qa_qc")
    scenario(review_rounds_with_issue=0, disagree=["finish"])
    earlier = tmp_path / "earlier"
    assert run_job(job_raw, earlier) == 3
    assert read_json(earlier / "agreements/milestone_m1_seq1.json")["agree"] is True
    assert read_json(earlier / "agreements/finish_seq1.json")["agree"] is False
    assert read_json(earlier / "audit_digest.json")["qa"] == "not configured"
    assert not (earlier / "qa.json").exists()

    if configure_qc:
        job_raw["roles"]["qa_qc"] = qc_role
    scenario(review_rounds_with_issue=0)
    run = tmp_path / "continued"
    assert run_job(job_raw, run, follow_on=earlier) == 0
    manifest = read_json(run / "follow_on.json")
    assert manifest["predecessor"] == str(earlier.resolve())
    assert manifest["predecessor_status"] == "escalated"
    assert manifest["carried"]["artifact_version"] == "v1"

    if configure_qc:
        digest = read_json(run / "audit_digest.json")
        assert digest["status"] == "finished"
        assert digest.get("qa") != "not configured"
        assert [call["role"] for call in digest["tokens"]].count("qa_qc") == 1
        qa = read_json(run / "qa.json")
        assert [(r["id"], r["result"]) for r in qa["results"]] == [("Q1", "pass")]
        assert NO_QC_NOTICE not in (run / "process.md").read_text(encoding="utf-8")
    else:
        assert_finished_without_qc(run, "v1")


def test_configured_qc_blocked_before_qa_is_not_reported_as_unconfigured(job_raw, tmp_path, scenario):
    scenario(review_rounds_with_issue=0, disagree=["milestone"])
    run = tmp_path / "blocked"
    assert run_job(job_raw, run) == 3
    assert read_json(run / "agreements/milestone_m1_seq1.json")["agree"] is False
    assert "qa_qc" in read_json(run / "roles_resolved.json")["roles"]
    assert not (run / "qa.json").exists()
    digest = read_json(run / "audit_digest.json")
    assert digest["status"] == "escalated"
    assert digest.get("qa") != "not configured"
