"""Tests for the tikitaka engine: charter section 10 required tests and guards."""
import ast
import json
import os
import sys
from pathlib import Path

import pytest
from conftest import FAKE, role

from tikitaka import access, follow_on, gates, preflight
from tikitaka.config import ConfigError, validate_job
from tikitaka.engine import Engine, Escalation
from tikitaka.seats import run_seat


def engine(job_raw, tmp_path, **kw):
    job = validate_job(job_raw, config_source=kw.pop("config_source", "agent"))
    return Engine(job, tmp_path / "run", check_tools=False, **kw)


# ---------- config (§2) ----------
def test_missing_mandatory_role_rejected(job_raw):
    del job_raw["roles"]["judge"]
    with pytest.raises(ConfigError, match="mandatory"):
        validate_job(job_raw)


def test_duplicate_seat_alias_rejected(job_raw):
    job_raw["roles"]["cold_reviewer"]["seat"] = "acc"
    with pytest.raises(ConfigError, match="duplicate seat"):
        validate_job(job_raw)


def test_new_role_needs_stage(job_raw):
    job_raw["roles"]["linter"] = role("lint")
    with pytest.raises(ConfigError, match="stage"):
        validate_job(job_raw)


def test_double_check_from_agent_config_ignored(job_raw):
    job_raw["double_check"] = {"enabled": True, "duration": {"type": "iterations", "n": 2}}
    job = validate_job(job_raw, config_source="agent")
    assert job.double_check["enabled"] is False and job.double_check_source.startswith("ignored")


def test_job_config_double_check_only_iterations(job_raw):
    job_raw["double_check"] = {"enabled": True, "duration": {"type": "session"}}
    with pytest.raises(ConfigError, match="only 'iterations'"):
        validate_job(job_raw, config_source="user")


# ---------- gates (§7) ----------
def _rev(role="accuracy_reviewer", seat="acc", ids=("A-acc-1",), fixable=True):
    return {"role": role, "seat": seat, "model": "m", "artifact_version": "v1", "verdict": "revise",
            "issues": [{"id": i, "location": "l", "problem": "p", "evidence": "e", "fix": "f", "severity": "major",
                        "fixable_in_loop": fixable} for i in ids]}


def _ver(items, improvements, nec, judge_items=()):
    return {"artifact_version": "v1", "plan_assessment": "", "process_assessment": "", "output_assessment": "",
            "items": items, "judge_items": list(judge_items), "improvements": improvements, "improvement_necessary": nec}


def test_review_id_prefix_enforced():
    with pytest.raises(gates.GateError, match="must start with"):
        gates.validate_review(_rev(ids=("X-1",)), role="accuracy_reviewer", seat="acc")


def test_invalid_output_rejected():
    for bad in ("", "no json here", "```json\n{broken\n```"):
        with pytest.raises(gates.GateError):
            gates.extract_json(bad)


def test_verdict_consistency_and_coverage():
    revs = [_rev()]
    ok = gates.validate_verdict(_ver([{"id": "A-acc-1", "decision": "improve", "reason": "r"}], ["[A-acc-1] do"], "yes"), revs)
    assert ok["_driving"] == ["A-acc-1"]
    cases = [
        (_ver([{"id": "A-acc-1", "decision": "improve", "reason": "r"}], ["[A-acc-1] do"], "no"), "inconsistent"),
        (_ver([{"id": "A-acc-1", "decision": "improve", "reason": "r"}], ["do it"], "yes"), "without item id"),
        (_ver([{"id": "A-acc-1", "decision": "keep", "reason": "r"}], ["[A-acc-1] do"], "no"), "non-driving"),
        (_ver([{"id": "A-acc-1", "decision": "improve", "reason": "r"}], [], "yes"), "missing from improvements"),
        (_ver([], [], "no"), "without a decision"),
    ]
    for v, msg in cases:
        with pytest.raises(gates.GateError, match=msg):
            gates.validate_verdict(v, [_rev()])


def test_improve_on_non_fixable_fails_unless_overridden():
    revs = [_rev(fixable=False)]
    with pytest.raises(gates.GateError, match="non-fixable"):
        gates.validate_verdict(_ver([{"id": "A-acc-1", "decision": "improve", "reason": "r"}], ["[A-acc-1] x"], "yes"), revs)
    v = gates.validate_verdict(_ver([{"id": "A-acc-1", "decision": "improve", "reason": "fixable after all",
                                      "fixable_override": True}], ["[A-acc-1] x"], "yes"), [_rev(fixable=False)])
    assert v["improvement_necessary"] == "yes"


def test_duplicate_issue_ids_rejected():
    with pytest.raises(gates.GateError, match="duplicate"):
        gates.check_unique_ids([_rev(), _rev()])


def test_agreement_needs_orchestrator_proposal():
    rec = {"type": "finish", "proposal": {}, "role": "judge", "model": "m", "agree": True, "reasons": "r"}
    with pytest.raises(gates.GateError, match="proposal"):
        gates.validate_agreement(rec, decision_type="finish")


def test_qa_pass_needs_verbatim_quote():
    d = {"role": "qa_qc", "results": [{"id": "Q1", "result": "pass", "evidence": "not in the text"}]}
    with pytest.raises(gates.GateError, match="verbatim"):
        gates.validate_qa(d, functions=["f"], artifact_text="hello world")


@pytest.mark.parametrize("change", [{"id": "Q0"}, {"kind": "other"}, {"kind": None}, {"note": " "}])
def test_qa_finding_validates_function_kind_and_note(change):
    row = {"id": "Q1", "result": "fail", "evidence": "", "kind": "real", "note": "missing", **change}
    with pytest.raises(gates.GateError):
        gates.validate_qa({"role": "qa_qc", "results": [row]}, functions=["feature"], artifact_text="text")


# ---------- access (§5) ----------
def test_worker_env_scrubbed_and_override_per_role():
    base = {"PATH": "x", "GH_TOKEN": "s", "GOOGLE_APPLICATION_CREDENTIALS": "c", "ANTHROPIC_API_KEY": "k"}
    env = access.worker_env("builder", [], base)
    assert env == {"PATH": "x"}
    ov = [{"roles": ["builder"], "access": ["GOOGLE_APPLICATION_CREDENTIALS"]}]
    assert "GOOGLE_APPLICATION_CREDENTIALS" in access.worker_env("builder", ov, base)
    assert "GOOGLE_APPLICATION_CREDENTIALS" not in access.worker_env("judge", ov, base)


def _write(root, rel, d):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d), encoding="utf-8")


def test_override_not_inherited_by_new_project(settings_root):
    _write(settings_root, "projects/p1.json", {"overrides": [{"roles": ["builder"], "access": ["X"]}]})
    assert access.active_overrides(project="p1", session_id=None, hub=None, cli_overrides=[])
    assert access.active_overrides(project="p2", session_id=None, hub=None, cli_overrides=[]) == []


def test_override_not_inherited_by_new_session(settings_root):
    _write(settings_root, "sessions/s1.json", {"overrides": [{"roles": ["builder"], "access": ["X"]}]})
    assert access.active_overrides(project=None, session_id="s1", hub=None, cli_overrides=[])
    assert access.active_overrides(project=None, session_id="s2", hub=None, cli_overrides=[]) == []


def test_project_complete_clears_overrides(settings_root):
    _write(settings_root, "projects/p1.json", {"overrides": [{"roles": ["builder"], "access": ["X"]}],
                                               "double_check": {"enabled": True}})
    access.clear_project_overrides("p1")
    assert access.active_overrides(project="p1", session_id=None, hub=None, cli_overrides=[]) == []
    assert "double_check" not in json.loads((settings_root / "projects/p1.json").read_text())


def test_completed_project_in_index_grants_nothing(settings_root, tmp_path):
    hub = tmp_path / "hub"
    (hub / "00.ABOUT").mkdir(parents=True)
    (hub / "00.ABOUT/PROJECT_REGISTRY.json").write_text(json.dumps({"projects": [{"canonical_slug": "p1", "display_name": "P One"}]}))
    (hub / "00.ABOUT/PROJECT_INDEX.md").write_text("| project_name | status |\n| --- | --- |\n| P One | completed |\n")
    _write(settings_root, "projects/p1.json", {"overrides": [{"roles": ["builder"], "access": ["X"]}]})
    assert access.active_overrides(project="p1", session_id=None, hub=hub, cli_overrides=[]) == []


def test_override_in_job_config_rejected(job_raw, tmp_path, scenario):
    scenario()
    job_raw["overrides"] = [{"roles": ["builder"], "access": ["GH_TOKEN"]}]
    e = engine(job_raw, tmp_path)
    e.run()
    ov = json.loads((tmp_path / "run/overrides.json").read_text())
    assert ov["accepted"] == [] and ov["rejected"][0]["source"] == "job config"


# ---------- double-check durations (§3.6) ----------
def test_double_check_iterations_window(job_raw):
    job_raw["double_check"] = {"enabled": True, "duration": {"type": "iterations", "n": 2}}
    job = validate_job(job_raw, config_source="user")
    act = [access.double_check_state(job, session_id=None, run_round=r)["active"] for r in (1, 2, 3)]
    assert act == [True, True, False]


def test_double_check_session_scope(job_raw, settings_root):
    _write(settings_root, "sessions/s1.json", {"double_check": {"enabled": True}})
    job = validate_job(job_raw)
    assert access.double_check_state(job, session_id="s1", run_round=5)["active"]
    assert not access.double_check_state(job, session_id="s2", run_round=5)["active"]


def test_double_check_project_scope(job_raw, settings_root):
    _write(settings_root, "projects/p1.json", {"double_check": {"enabled": True}})
    job_raw["project"] = "p1"
    job = validate_job(job_raw)
    assert access.double_check_state(job, session_id="s1", run_round=1)["active"]
    assert access.double_check_state(job, session_id="s9", run_round=1)["active"]
    job_raw["project"] = "p2"
    assert not access.double_check_state(validate_job(job_raw), session_id="s1", run_round=1)["active"]


def test_double_check_active_without_pair_escalates(job_raw, tmp_path, scenario, settings_root):
    scenario()
    _write(settings_root, "sessions/s1.json", {"double_check": {"enabled": True}})
    e = engine(job_raw, tmp_path, session_id="s1")
    assert e.run() == "escalated"
    assert "second reviewer pair" in (tmp_path / "run/ESCALATION.md").read_text()


def test_double_check_runs_four_reviewers(job_raw, tmp_path, scenario, settings_root):
    scenario()
    job_raw["roles"]["accuracy_reviewer_2"] = role("acc2")
    job_raw["roles"]["cold_reviewer_2"] = role("cold2")
    _write(settings_root, "sessions/s1.json", {"double_check": {"enabled": True}})
    assert engine(job_raw, tmp_path, session_id="s1").run() == "finished"
    assert len(list((tmp_path / "run/reviews").glob("m1_r1_*.json"))) == 4


# ---------- preflight / tool fixes ----------
def test_argv_limit():
    with pytest.raises(preflight.PreflightError, match="stdin"):
        preflight.check_argv(["x", "y" * 9000])


def test_codex_sandbox_explicit_and_safe():
    args = preflight.codex_sandbox_args("accuracy_reviewer", None, platform="win32")
    assert args[:2] == ["-s", "read-only"] and 'windows.sandbox="mxc"' in args
    assert not any("elevated" in a for a in args)
    assert not any("windows.sandbox" in a for a in preflight.codex_sandbox_args("accuracy_reviewer", None, platform="linux"))
    with pytest.raises(preflight.PreflightError):
        preflight.codex_sandbox_args("accuracy_reviewer", "danger-full-access", platform="win32")
    with pytest.raises(preflight.PreflightError, match="workspace-write"):
        preflight.codex_sandbox_args("builder", "workspace-write", platform="win32")


def test_fresh_codex_seat_is_started_with_mxc(monkeypatch, tmp_path):
    from tikitaka import seats
    from tikitaka.config import Role
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)
    monkeypatch.setattr(seats.sys, "platform", "win32")
    monkeypatch.setattr(preflight.sys, "platform", "win32")
    argv = seats.build_argv(Role("accuracy_reviewer", "rev1", "codex", model="m", effort="high"), tmp_path / "o.md")
    i = argv.index('windows.sandbox="mxc"')
    assert argv[i - 1] == "-c" and argv[argv.index("-s") + 1] == "read-only"
    assert not any("elevated" in str(a) for a in argv)


def test_run_lock_is_exclusive(tmp_path):
    with preflight.RunLock(tmp_path / "out"):
        with pytest.raises(preflight.PreflightError, match="another runner"):
            with preflight.RunLock(tmp_path / "out"):
                pass


def test_watcher_with_true_stop_condition_refused():
    with pytest.raises(preflight.PreflightError, match="already true"):
        preflight.start_watcher(lambda: True)
    assert preflight.start_watcher(lambda: False)


def test_missing_application_refused():
    with pytest.raises(preflight.PreflightError, match="not found"):
        preflight.resolve_application("definitely-not-a-cli-xyz")


def test_expired_login_detected():
    with pytest.raises(preflight.PreflightError, match="login expired"):
        preflight.run_logins(["gcloud"], {"gcloud": [sys.executable, "-c", "import sys; sys.exit(1)"]})
    assert preflight.run_logins(["ok"], {"ok": [sys.executable, "-c", "pass"]})[0]["ok"]


def test_claude_seat_gets_bg_wait_env_after_scrub(tmp_path, monkeypatch, scenario):
    dump = tmp_path / "env.txt"
    scenario(env_dump=str(dump))
    from tikitaka import seats
    from tikitaka.config import Role
    monkeypatch.setattr(seats, "build_argv", lambda r, out: [sys.executable, "-I", str(FAKE)])
    env = access.worker_env("cold_reviewer", [], {**os.environ, "ANTHROPIC_API_KEY": "k"})
    run_seat(Role("cold_reviewer", "rev2", "claude", "m", "high"), "You are the X", out_prefix=tmp_path / "c", env=env)
    names = json.loads(dump.read_text().splitlines()[0])
    assert "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS" in names and "ANTHROPIC_API_KEY" not in names


# ---------- engine end-to-end ----------
def test_full_run_finishes_with_records(job_raw, tmp_path, scenario):
    scenario(review_rounds_with_issue=1)
    e = engine(job_raw, tmp_path)
    assert e.run() == "finished"
    run = tmp_path / "run"
    for f in ("plan.md", "process.md", "tokens.json", "qa.json", "qa_findings.json", "AUDIT.md", "overrides.json",
              "double_check.json", "agreements/plan_approval_seq1.json", "agreements/milestone_m1_seq1.json",
              "agreements/finish_seq1.json", "verdicts/m1_r1_judge.json", "verdicts/m1_r2_judge.json",
              "artifacts/v2.changes.md"):
        assert (run / f).exists(), f
    assert e.v == 2 and not e.stopped_by_cap
    tokens = json.loads((run / "tokens.json").read_text())
    assert {t["role"] for t in tokens} >= {"builder", "accuracy_reviewer", "cold_reviewer", "judge", "qa_qc", "auditor"}
    assert json.loads((run / "qa_findings.json").read_text()) == []


def test_stopped_by_cap(job_raw, tmp_path, scenario):
    scenario(review_rounds_with_issue=99)
    job_raw["max_iterations"] = 2
    e = engine(job_raw, tmp_path)
    assert e.run() == "finished" and e.stopped_by_cap and e.v == 2
    assert "stopped by cap" in (tmp_path / "run/process.md").read_text()


def test_judge_disagreement_blocks_plan(job_raw, tmp_path, scenario):
    scenario(disagree=["plan_approval"])
    e = engine(job_raw, tmp_path)
    assert e.run() == "escalated" and e.v == 0
    assert json.loads((tmp_path / "run/agreements/plan_approval_seq1.json").read_text())["agree"] is False


def test_skipping_a_gate_is_refused(job_raw, tmp_path, scenario):
    scenario()
    e = engine(job_raw, tmp_path)
    e.overrides = []
    with pytest.raises(Escalation):
        e.require_gate("finish")


def test_invalid_reviews_reinvoked_then_never_reach_judge(job_raw, tmp_path, scenario):
    scenario(bad_review=True)
    e = engine(job_raw, tmp_path)
    assert e.run() == "escalated"
    proc = (tmp_path / "run/process.md").read_text()
    assert proc.count("gate REJECT review accuracy_reviewer") == 3
    assert not list((tmp_path / "run/verdicts").glob("*.json"))


def test_seat_replacement_after_retries(job_raw, tmp_path, scenario):
    scenario(bad_review=True)
    job_raw["roles"]["accuracy_reviewer"]["replacement"] = {"seat": "acc_b", "cli": "fake", "script": str(FAKE)}
    e = engine(job_raw, tmp_path)
    e.run()
    assert any(r["to"] == "acc_b" for r in e.replacements)


@pytest.mark.parametrize(("switch", "accept", "expected", "version", "rounds"), [
    (None, True, "not requested", 2, 2),
    (True, True, "accepted", 3, 3),
    (True, False, "not accepted", 2, 3),
])
def test_advisory_qc_findings_and_final_version(job_raw, tmp_path, scenario, switch, accept, expected, version, rounds):
    if switch is not None:
        job_raw["qa_fix"] = switch
    job_raw.update(milestones=["draft", "delivery"], max_run_rounds=3,
                   planned_functions=["export entries", "format headings", "state the function"])
    job_raw["roles"]["auditor"] = {"seat": "audit", "cli": "internal"}
    scenario(review_rounds_with_issue=0, qa_findings={"Q1": "real", "Q2": "cosmetic"}, qa_accept=accept)
    e = engine(job_raw, tmp_path)
    assert e.run() == "finished"
    run = e.log.dir

    def read(name):
        return (run / name).read_text(encoding="utf-8")

    digest = json.loads(read("audit_digest.json"))
    findings = [{"id": "Q1", "function": "export entries", "kind": "real", "note": "QC note for Q1"},
                {"id": "Q2", "function": "format headings", "kind": "cosmetic", "note": "QC note for Q2"}]
    assert json.loads(read("qa_findings.json")) == digest["qa_findings"] == findings
    assert digest["qa"] == "advisory" and digest["qa_version"] == "v2"
    assert digest["qa_counts"] == {"pass": 1, "fail": 2, "real": 1, "cosmetic": 1}
    assert digest["qa_fix"]["status"] == expected
    assert digest["issue_ups"] == [] and digest["run_rounds"] == rounds
    assert [t["role"] for t in digest["tokens"]].count("qa_qc") == 1
    assert [r["result"] for r in json.loads(read("qa.json"))["results"]] == ["fail", "fail", "pass"]
    assert not (run / "qa_rerun.json").exists()
    assert not list((run / "agreements").glob("qa_*"))
    assert (run / "agreements/finish_seq1.json").is_file()
    assert read("process.md").index("agreement milestone_m2: agree=True") < read("process.md").index(" -> qa_0:")
    assert read("process.md").index("QC findings (advisory)") < read("process.md").index(" -> agree_finish_0:")
    audit = read("AUDIT.md")
    assert "## QC findings (advisory)" in audit and f"QC fix: {expected}" in audit
    for f in findings:
        assert all(str(f[key]) in audit for key in ("function", "kind", "note"))

    assert digest["final_version"] == f"v{version}"
    artifact = read(f"artifacts/v{version}_a.md")
    finish = read("calls/agree_finish_0_jdg.prompt.md").split("===== EVIDENCE =====\n", 1)[1]
    assert f"ARTIFACT v{version}:\n{artifact}" in finish
    assert all(f["note"] in finish for f in findings)
    assert f'"status": "{expected}"' in finish
    manifest, carried, _, _ = follow_on.read(run)
    assert manifest["carried"]["artifact_version"] == f"v{version}" and carried == artifact
    if switch:
        work = read("calls/qafix_r1_build_bld.prompt.md").split("===== IMPROVEMENTS (sole work list) =====")[1]
        assert "export entries" in work and "QC note for Q1" in work
        assert "format headings" not in work and "state the function" not in work
        assert json.loads(read("verdicts/qafix_judge.json"))["accept"] is accept
        assert (run / "artifacts/v3_a.md").exists() is accept
    else:
        assert not list((run / "calls").glob("qafix*"))


@pytest.mark.parametrize("assigned_auditor", [False, True])
def test_unavailable_qc_reaches_finish(job_raw, tmp_path, scenario, assigned_auditor):
    job_raw["qa_fix"] = True
    if not assigned_auditor:
        job_raw["roles"]["auditor"] = {"seat": "audit", "cli": "internal"}
    scenario(review_rounds_with_issue=0, qa_findings={"Q1": "unclassified"})
    e = engine(job_raw, tmp_path)
    assert e.run() == "finished"
    run = e.log.dir
    error = "qa Q1: kind must be real or cosmetic"
    digest = json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))
    assert (digest["status"], digest["final_version"], digest["issue_ups"]) == ("finished", "v1", [])
    assert json.loads((run / "issue_ups.json").read_text(encoding="utf-8")) == []
    assert (digest["qa"], digest["qa_version"], digest["qa_error"]) == ("unavailable", "v1", error)
    assert digest["qa_fix"] == {"status": "skipped", "reason": "no valid QC report"}
    assert [t["role"] for t in digest["tokens"]].count("qa_qc") == 3
    assert f"QC report unavailable for v1: {error}" in digest["process"]
    assert not (run / "qa.json").exists() and not (run / "qa_findings.json").exists()
    assert not list((run / "calls").glob("qafix*"))
    assert json.loads((run / "agreements/finish_seq1.json").read_text(encoding="utf-8"))["agree"] is True
    prompt = (run / "calls/agree_finish_0_jdg.prompt.md").read_text(encoding="utf-8")
    evidence = prompt.split("===== EVIDENCE =====\n")[1]
    artifact = (run / "artifacts/v1_a.md").read_text(encoding="utf-8")
    assert f"ARTIFACT v1:\n{artifact}" in evidence and f"QC report unavailable: {error}" in evidence
    audit = (run / "AUDIT.md").read_text(encoding="utf-8")
    narrative, section = audit.split("## QC report unavailable")
    if assigned_auditor:
        assert narrative.strip() == (run / "calls/audit_aud.md").read_text(encoding="utf-8").strip()
    assert "Version submitted: v1" in section and error in section
    assert "QC fix: skipped — no valid QC report" in section


def test_assigned_auditor_gets_engine_qc_section(job_raw, tmp_path, scenario):
    job_raw.update(qa_fix=True, planned_functions=["export entries", "format headings"])
    scenario(review_rounds_with_issue=0, qa_findings={"Q1": "real", "Q2": "cosmetic"}, qa_accept=False)
    e = engine(job_raw, tmp_path)
    assert e.run() == "finished"
    run = e.log.dir
    audit = (run / "AUDIT.md").read_text(encoding="utf-8")
    narrative, section = audit.split("## QC findings (advisory)")
    assert narrative.strip() == (run / "calls/audit_aud.md").read_text(encoding="utf-8").strip()
    assert "Fake audit" in narrative and "QC read v1" in section
    assert "- Q1 (real) export entries — QC note for Q1" in section
    assert "- Q2 (cosmetic) format headings — QC note for Q2" in section
    assert "QC fix: not accepted — outside scope" in section


def test_qc_fix_builder_issue_up_records_interruption(job_raw, tmp_path, scenario):
    from test_intent import decision

    job_raw["qa_fix"] = True
    record = decision(authority="outside", route="issue_up")
    scenario(review_rounds_with_issue=0, qa_fail_first=True, builder_decision_build=2, builder_decisions=[record])
    e = engine(job_raw, tmp_path)
    assert e.run() == "escalated"
    digest = json.loads((e.log.dir / "audit_digest.json").read_text(encoding="utf-8"))
    issue, = digest["issue_ups"]
    assert (issue["id"], issue["milestone"], issue["kind"]) == (record["id"], "qafix", "issue_up")
    assert digest["qa_fix"] == {"status": "interrupted", "reason": issue["reason"]}
    assert f"QC fix interrupted: {issue['reason']}" in digest["process"]
    assert digest["final_version"] == "v1" and digest["run_rounds"] == 2
    assert digest["tokens"][-1]["role"] == "builder"
    assert not (e.log.dir / "agreements/finish_seq1.json").exists()


def test_missing_qc_kind_retries_and_cosmetic_only_skips_fix(job_raw, tmp_path, scenario):
    job_raw["qa_fix"] = True
    scenario(review_rounds_with_issue=0, qa_findings={"Q1": "cosmetic"}, qa_omit_kind_first=True)
    e = engine(job_raw, tmp_path)
    assert e.run() == "finished"
    run = e.log.dir
    digest = json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))
    assert digest["qa_fix"] == {"status": "skipped", "reason": "no real findings"}
    assert digest["qa_findings"][0]["kind"] == "cosmetic"
    assert [t["role"] for t in digest["tokens"]].count("qa_qc") == 2
    assert digest["process"].count("gate REJECT qa attempt") == 1
    assert not list((run / "calls").glob("qafix*"))
    assert e.v == e.run_round == 1


def test_qc_work_list_has_no_dead_conditional():
    import inspect
    import textwrap
    methods = [Engine._qa_phase]
    if hasattr(Engine, "_bounded_fix"):
        methods.append(Engine._bounded_fix)
    for method in methods:
        tree = ast.parse(textwrap.dedent(inspect.getsource(method)))
        assert not any(isinstance(node, ast.IfExp) and isinstance(node.test, ast.Constant)
                       and node.test.value is False for node in ast.walk(tree))


def test_user_cutoff_logged_and_incomplete(job_raw, tmp_path, scenario):
    scenario(sleep=3)
    job_raw["roles"]["builder"]["cutoff_seconds"] = 1
    e = engine(job_raw, tmp_path)
    assert e.run() == "escalated"
    cut = json.loads((tmp_path / "run/cutoffs.json").read_text())
    assert cut[0]["trigger"] == "user request"


def test_no_cutoff_by_default(job_raw, tmp_path, scenario):
    scenario(sleep=1, review_rounds_with_issue=0)
    assert engine(job_raw, tmp_path).run() == "finished"
    assert not (tmp_path / "run/cutoffs.json").exists()


def test_extension_role_dispatched_by_stage(job_raw, tmp_path, scenario):
    scenario(review_rounds_with_issue=0)
    job_raw["roles"]["linter"] = role("lint", stage="review", hands_off_to="judge", instruction="lint it")
    assert engine(job_raw, tmp_path).run() == "finished"
    assert (tmp_path / "run/extensions/review_linter.json").exists()


def test_consultation_logged(job_raw, tmp_path, scenario):
    scenario()
    e = engine(job_raw, tmp_path)
    e.overrides = []
    e.consult("plan", "is the plan ok?")
    rec = json.loads((tmp_path / "run/consultations/1.json").read_text())
    assert rec["step"] == "plan" and rec["question"]


def test_token_count_excludes_cache_reads():
    from tikitaka.seats import _sum_usage
    assert _sum_usage({"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": 1000,
                       "cache_creation_input_tokens": 20}) == (35, 1000)


def test_artifact_with_code_fences_captured_whole(job_raw, tmp_path, scenario):
    """A README with code blocks must survive the builder protocol."""
    scenario(review_rounds_with_issue=0)
    assert engine(job_raw, tmp_path).run() == "finished"
    art = (tmp_path / "run/artifacts/v1_a.md").read_text()
    assert "TAIL-AFTER-CODE-BLOCK" in art and "```sh" in art


def test_claude_seat_isolated_from_mcp_and_settings():
    from tikitaka import seats
    from tikitaka.config import Role
    import shutil as _sh
    if not _sh.which("claude"):
        pytest.skip("claude not installed")
    argv = seats.build_argv(Role("cold_reviewer", "rev2", "claude", "m", "high"), Path("o.md"))
    assert "--strict-mcp-config" in argv and argv[argv.index("--setting-sources") + 1] == ""


def test_builder_prompt_and_parser_use_same_delimiters(job_raw):
    from tikitaka import prompts
    from tikitaka.config import validate_job
    p = prompts.builder(validate_job(job_raw), "plan", "spec", "", None, None)
    src = (Path(__file__).resolve().parents[2] / "orchestrate/tikitaka/engine.py").read_text(encoding="utf-8")
    assert "<<<ARTIFACT" in p and "ARTIFACT>>>" in p and "<<<ARTIFACT" in src
