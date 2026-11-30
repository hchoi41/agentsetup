import json

import pytest
from conftest import FAKE

from tikitaka.__main__ import main
from tikitaka.config import ConfigError, validate_job
from tikitaka.engine import Engine


@pytest.mark.parametrize("key", ["max_iterations", "max_run_rounds"])
@pytest.mark.parametrize("value", [1, 12, "12"])
def test_round_limit_endpoints(job_raw, key, value):
    assert getattr(validate_job({**job_raw, key: value}), key) == int(value)


@pytest.mark.parametrize(("key", "scope"), [
    ("max_iterations", "per milestone loop"), ("max_run_rounds", "across the run"),
])
@pytest.mark.parametrize("limit", [0, -1, 13, 12.5, 2.5, True, None, "invalid"])
def test_rejects_invalid_round_limit(job_raw, key, scope, limit):
    with pytest.raises(ConfigError) as exc:
        validate_job({**job_raw, key: limit})
    assert str(exc.value) == f"{key} must be a whole number from 1 to 12 {scope} (12 is the maximum tikitaka)"


def test_round_limits_default_to_ten(job_raw):
    del job_raw["max_iterations"]
    job = validate_job(job_raw)
    assert (job.max_iterations, job.max_run_rounds) == (10, 10)


def test_round_limit_cli_message(job_raw, tmp_path, capsys):
    config = tmp_path / "job.json"
    config.write_text(json.dumps({**job_raw, "max_run_rounds": 13}), encoding="utf-8")
    run = tmp_path / "run"
    assert main(["run", "--config", str(config), "--run-dir", str(run)]) == 1
    assert capsys.readouterr().err.splitlines() == [
        "invalid job: max_run_rounds must be a whole number from 1 to 12 across the run (12 is the maximum tikitaka)"
    ]
    assert not run.exists()


def test_run_cap_stops_later_rounds_but_keeps_milestone_agreements(job_raw, tmp_path, scenario):
    job_raw.update(milestones=["draft", "revision", "delivery"], max_iterations=2, max_run_rounds=3)
    scenario(review_rounds_with_issue=99)
    run = tmp_path / "run"
    engine = Engine(validate_job(job_raw), run)
    assert engine.run() == "finished"
    assert (engine.v, engine.run_round, engine.stopped_by_cap) == (3, 3, True)
    assert {p.name for p in (run / "verdicts").glob("*.json")} == {
        "m1_r1_judge.json", "m1_r2_judge.json", "m2_r1_judge.json",
    }
    assert not list((run / "calls").glob("m3_r*"))
    expected = {"m2": "max_run_rounds=3 stopped the requested revision at m2 r1; artifact v3 unchanged",
                "m3": "max_run_rounds=3 withheld all rounds for m3; artifact v3 unchanged"}
    process = (run / "process.md").read_text(encoding="utf-8")
    for mk, milestone, version in [("m1", "draft", 2), ("m2", "revision", 3), ("m3", "delivery", 3)]:
        key = f"milestone_{mk}"
        agreement = json.loads((run / f"agreements/{key}_seq1.json").read_text(encoding="utf-8"))
        action = f"declare milestone {mk} ({milestone}) reached"
        assert agreement["agree"] is True and agreement["proposal"]["action"] == action
        prompt = (run / f"calls/agree_{key}_0_jdg.prompt.md").read_text(encoding="utf-8")
        artifact = (run / f"artifacts/v{version}_a.md").read_text(encoding="utf-8")
        assert f"ARTIFACT v{version}:\n{artifact}" in prompt
        sent, = [line for line in process.splitlines() if f"agreement proposal {key}: " in line]
        assert f"action={action!r}" in sent
        assert process.index(sent) < process.index(f" -> agree_{key}_0:") < process.index(f"agreement {key}: agree=True")
        if mk in expected:
            assert expected[mk] in prompt and expected[mk] in sent
    digest = json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))
    assert digest["run_rounds"] == digest["max_run_rounds"] == 3
    assert "stopped by cap: max_run_rounds=3 reached at m2 r1" in digest["process"]
    assert "stopped by cap: max_run_rounds=3 reached before m3" in digest["process"]


@pytest.mark.parametrize(("kind", "key"), [
    ("plan_approval", "plan_approval"), ("milestone", "milestone_m1"), ("finish", "finish"),
])
def test_wrong_agreement_action_retries_without_recording_approval(job_raw, tmp_path, scenario, kind, key):
    scenario(review_rounds_with_issue=0, mismatch_agreement=kind)
    run = tmp_path / "run"
    assert Engine(validate_job(job_raw), run).run() == "escalated"
    assert not list((run / "agreements").glob(f"{key}_seq*.json"))
    process = (run / "process.md").read_text(encoding="utf-8")
    for attempt in range(3):
        assert f"agreement {key} invalid (attempt {attempt + 1}): proposal action differs" in process
        reply = (run / f"calls/agree_{key}_{attempt}_jdg.md").read_text(encoding="utf-8")
        assert '"action": "unrelated action"' in reply


@pytest.mark.parametrize("rounds", [1, 11])
def test_no_revision_on_last_available_round(job_raw, tmp_path, scenario, rounds):
    job_raw.update(max_iterations=rounds, max_run_rounds=rounds, qa_fix=False)
    scenario(review_rounds_with_issue=rounds - 1)
    run = tmp_path / "run"
    assert Engine(validate_job(job_raw), run).run() == "finished"
    verdict = json.loads((run / f"verdicts/m1_r{rounds}_judge.json").read_text(encoding="utf-8"))
    digest = json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))
    assert verdict["improvement_necessary"] == "no"
    assert digest["run_rounds"] == rounds and digest["stopped_by_cap"] is False
    assert "stopped by cap" not in (run / "process.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(("requested", "kind"), [(True, "real"), (False, "real"), (True, "invalid")])
def test_qc_fix_cannot_create_first_artifact(job_raw, tmp_path, scenario, requested, kind):
    job_raw.update(token_cap=0, max_run_rounds=1, qa_fix=requested)
    scenario(qa_findings={"Q1": kind})
    run = tmp_path / "run"
    assert Engine(validate_job(job_raw), run).run() == "finished"
    digest = json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))
    assert (digest["final_version"], digest["run_rounds"]) == ("v0", 0)
    assert digest["qa_fix"] == {"status": "skipped", "reason": "no artifact built"}
    assert not list((run / "artifacts").iterdir())
    assert not list((run / "calls").glob("qafix*"))
    agreement = json.loads((run / "agreements/milestone_m1_seq1.json").read_text(encoding="utf-8"))
    assert "no artifact was built" in agreement["proposal"]["reasons"].lower()


def test_qc_fix_skipped_at_run_cap(job_raw, tmp_path, scenario):
    job_raw.update(max_run_rounds=1, qa_fix=True)
    scenario(review_rounds_with_issue=0, qa_fail_first=True)
    run = tmp_path / "run"
    engine = Engine(validate_job(job_raw), run)
    assert engine.run() == "finished"
    digest = json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))
    assert (digest["run_rounds"], digest["final_version"], digest["stopped_by_cap"]) == (1, "v1", True)
    assert digest["qa_fix"] == {"status": "skipped", "reason": "max_run_rounds reached"}
    assert [t["role"] for t in digest["tokens"]].count("qa_qc") == 1
    assert not list((run / "calls").glob("qafix*"))
    assert (run / "agreements/finish_seq1.json").is_file()


def test_qc_fix_malformed_decisions_record_interruption(job_raw, tmp_path, scenario):
    job_raw.update(qa_fix=True, max_run_rounds=2)
    scenario(review_rounds_with_issue=0, qa_fail_first=True, builder_decision_build=2, builder_decisions={})
    run = tmp_path / "run"
    assert Engine(validate_job(job_raw), run).run() == "escalated"
    digest = json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))
    error = "decisions must be a list"
    assert (digest["status"], digest["final_version"], digest["run_rounds"]) == ("escalated", "v1", 2)
    assert digest["qa_fix"] == {"status": "interrupted", "reason": error}
    assert f"QC fix interrupted: {error} (final v1)" in digest["process"]
    issue, = digest["issue_ups"]
    assert (issue["milestone"], issue["reason"]) == ("qafix", f"invalid decision record: {error}")
    assert digest["tokens"][-1]["role"] == "builder"
    assert (run / "artifacts/v1_a.md").is_file() and not (run / "artifacts/v2_a.md").exists()
    assert not list((run / "agreements").glob("finish_*.json"))


def test_preset_qc_fix_skips_empty_builder_with_spare_round(job_raw, settings_root, tmp_path, scenario):
    folder = settings_root / "presets"
    folder.mkdir(parents=True)
    (settings_root / "agents.txt").write_text(f"worker | fake | {FAKE}\n", encoding="utf-8")
    lines = ["builder | | |", *(f"{name} | worker | fixture | high"
                                for name in ("accuracy_reviewer", "judge", "qa_qc"))]
    (folder / "preset-1.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    supplied = tmp_path / "draft.md"
    supplied.write_bytes(b"# Draft\r\n")
    job_raw.update(preset="preset-1", artifact=str(supplied), qa_fix=True, max_run_rounds=2)
    scenario(review_rounds_with_issue=0, qa_findings={"Q1": "real"})
    run = tmp_path / "run"
    assert Engine(validate_job(job_raw), run).run() == "finished"
    digest = json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))
    assert (digest["status"], digest["final_version"]) == ("finished", "v1")
    assert (run / "artifacts/v1_a.md").read_bytes() == supplied.read_bytes()
    assert digest["qa_counts"] == {"pass": 0, "fail": 1, "real": 1, "cosmetic": 0}
    assert digest["qa_fix"] == {"status": "skipped", "reason": "no builder assigned"}
    assert digest["run_rounds"] == 1 < digest["max_run_rounds"]
    assert digest["stopped_by_cap"] is False
    assert not list((run / "calls").glob("qafix*"))
