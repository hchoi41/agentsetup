"""Installer selection and vendor effort at the run entry point."""
import json
import subprocess
import sys
from unittest.mock import Mock

import pytest

from tikitaka import __main__ as cli
from tikitaka import preflight, profiles, seats, selection
from tikitaka.config import Role
from tikitaka.engine import Engine


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def hub(tmp_path):
    directory = tmp_path / "work" / "separate hub"
    directory.mkdir(parents=True)
    return directory


def launch(raw, run, hub, *args):
    config = run.with_suffix(".json")
    config.write_text(json.dumps(raw), encoding="utf-8")
    return cli.main(["run", "--config", str(config), "--run-dir", str(run), "--hub", str(hub), *args])


def guard_path():
    return selection.INSTALLATION_ROOT / "scripts" / "Assert-AgentCliSelection.ps1"


def vendor(seat, name):
    return {"seat": seat, "cli": name, "profile": name, "model": "fixture", "effort": "medium"}


def stub_profiles(monkeypatch):
    check = Mock(return_value=None)
    monkeypatch.setattr(cli, "_check_profiles", check)
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)
    monkeypatch.setattr(profiles, "resolve_job_profiles", lambda job: {})
    return check


@pytest.mark.parametrize("installed", [False, True])
def test_selection_allows_job(job_raw, tmp_path, hub, monkeypatch, scenario, installed):
    job_raw["roles"]["orchestrator"] = vendor("orch", "codex")
    job_raw["roles"]["accuracy_reviewer"]["replacement"] = vendor("alt-a", "claude")
    job_raw["roles"]["cold_reviewer"]["replacement"] = vendor("alt-c", "codex")
    guard = guard_path()
    if installed:
        guard.parent.mkdir(parents=True)
        guard.touch()
    command = Mock(return_value=subprocess.CompletedProcess([], 0, stdout="allowed"))
    monkeypatch.setattr(selection, "run_guard", command)
    profile_check = stub_profiles(monkeypatch)

    def check_order(job):
        assert command.call_count == int(installed)

    profile_check.side_effect = check_order
    scenario(review_rounds_with_issue=0)
    run = tmp_path / "run"
    assert launch(job_raw, run, hub) == 0
    assert read(run / "audit_digest.json")["status"] == "finished"
    assert read(run / "tokens.json")
    profile_check.assert_called_once()
    if installed:
        literal = selection._ps_literal
        script = (f"& {literal(guard)} -InstallationRoot {literal(selection.INSTALLATION_ROOT)} "
                  f"-HubRoot {literal(hub.resolve())} -RequiredClis @('claude','codex'); "
                  "if ($?) { exit 0 }; if ($LASTEXITCODE) { exit $LASTEXITCODE }; exit 1")
        command.assert_called_once_with(["pwsh", "-NoProfile", "-NonInteractive", "-Command", script])
        expected = f"Agent CLI selection guard {guard} exited 0"
    else:
        command.assert_not_called()
        expected = "Agent CLI selection guard: none installed"
    lines = (run / "process.md").read_text(encoding="utf-8").splitlines()
    assert len([line for line in lines if line.endswith(expected)]) == 1


@pytest.mark.parametrize(("login_rc", "status", "exit_code"), [
    (0, "preflight_ok", 0), (1, "preflight_failed", 1),
])
def test_preflight_only_runs_checks_without_seat_calls(job_raw, tmp_path, hub, monkeypatch, scenario, capsys,
                                                       login_rc, status, exit_code):
    guard = guard_path()
    guard.parent.mkdir(parents=True)
    guard.touch()
    command = Mock(return_value=subprocess.CompletedProcess([], 0, stdout=""))
    monkeypatch.setattr(selection, "run_guard", command)
    profile_check = Mock(wraps=cli._check_profiles)
    monkeypatch.setattr(cli, "_check_profiles", profile_check)
    login_marker = tmp_path / "login-checked"
    login = [sys.executable, "-c",
             "from pathlib import Path\nimport sys\nPath(sys.argv[1]).touch()\nsys.exit(int(sys.argv[2]))",
             str(login_marker), str(login_rc)]
    job_raw.update(require_logins=["fixture"], login_commands={"fixture": login})
    seat_marker = tmp_path / "seat-calls.jsonl"
    scenario(env_dump=str(seat_marker))
    run = tmp_path / "run"

    assert launch(job_raw, run, hub, "--preflight-only") == exit_code
    assert f"{status}: {run}" in capsys.readouterr().out
    command.assert_called_once()
    profile_check.assert_called_once()
    assert login_marker.is_file()
    assert set(read(run / "roles_resolved.json")["roles"]) == set(job_raw["roles"])
    assert read(run / "overrides.json") == {"accepted": [], "rejected": []}
    digest = read(run / "audit_digest.json")
    assert (digest["status"], digest["tokens"], digest["final_version"]) == (status, [], "v0")
    assert f"Agent CLI selection guard {guard} exited 0" in digest["process"]
    assert ("preflight ok" if login_rc == 0 else "login expired or missing") in digest["process"]
    assert status in (run / "AUDIT.md").read_text(encoding="utf-8")
    assert not list((run / "calls").glob("*"))
    assert not seat_marker.exists()
    assert not (run / "run.lock").exists()


@pytest.mark.parametrize("case", ["root", "root-parent", "hub", "hub-parent", "folder",
                                  "denied", "denied-follow-on", "missing-pwsh"])
def test_selection_refuses_before_profiles_and_all_seats(job_raw, tmp_path, hub, monkeypatch, capsys, case):
    guard = guard_path()
    root = selection.INSTALLATION_ROOT
    job_raw["roles"]["orchestrator"] = vendor("orch", "codex")
    command = Mock(return_value=subprocess.CompletedProcess([], 37, stdout="selection is none\nsecond line\n"))
    monkeypatch.setattr(selection, "run_guard", command)
    roots = {"root": root, "root-parent": root.parent, "hub": hub, "hub-parent": hub.parent}
    if case in roots:
        state = roots[case] / "00.ABOUT" / "AGENT_CLI_SETUP.json"
        state.parent.mkdir(parents=True)
        state.write_text("{}", encoding="utf-8")
        expected = (f"Agent CLI selection state exists, but its guard is missing: {guard}. "
                    "Repair the installation before running a job.")
    elif case == "folder":
        guard.mkdir(parents=True)
        expected = f"Agent CLI selection guard is not a file: {guard}"
    else:
        guard.parent.mkdir(parents=True)
        guard.touch()
        if case == "missing-pwsh":
            command.side_effect = FileNotFoundError("pwsh")
            expected = f"Cannot check agent CLI selection using {guard}: pwsh"
        else:
            expected = f"Agent CLI selection guard {guard} exited 37: the saved agent CLI selection does not allow this job"

    args = []
    if case == "denied-follow-on":
        prior = tmp_path / "prior"
        prior.mkdir()
        (prior / "audit_digest.json").write_text('{"final_version":"v0"}', encoding="utf-8")
        args = ["--follow-on", str(prior)]

    profile_check = Mock(side_effect=AssertionError("unexpected profile check"))
    resolve_profiles = Mock(side_effect=AssertionError("unexpected profile resolution"))
    seat = Mock(side_effect=AssertionError("unexpected seat call"))
    monkeypatch.setattr(cli, "_check_profiles", profile_check)
    monkeypatch.setattr(profiles, "resolve_job_profiles", resolve_profiles)
    monkeypatch.setattr(Engine, "_call", seat)
    run = tmp_path / "run"
    assert launch(job_raw, run, hub, *args) == (37 if case.startswith("denied") else 1)
    output = capsys.readouterr().out
    assert expected in output and f"preflight_failed: {run}" in output
    assert read(run / "audit_digest.json")["status"] == "preflight_failed"
    process = (run / "process.md").read_text(encoding="utf-8")
    assert sum(expected in line for line in process.splitlines()) == 1
    if case.startswith("denied"):
        assert "selection is none\nsecond line" in output
        assert "selection is none second line" in process
    assert command.call_count == int(case.startswith("denied") or case == "missing-pwsh")
    profile_check.assert_not_called()
    resolve_profiles.assert_not_called()
    seat.assert_not_called()
    assert not (run / "calls").exists()


@pytest.mark.parametrize("name,replacement", [("codex", False), ("claude", True)])
def test_effort_issue_up_then_corrected_job_finishes(job_raw, tmp_path, hub, monkeypatch, scenario, name, replacement):
    role_name = "accuracy_reviewer" if replacement else "source_checker"
    assignment = vendor("reader", name)
    del assignment["effort"]
    if replacement:
        job_raw["roles"][role_name]["replacement"] = assignment
    else:
        job_raw["roles"][role_name] = assignment
    check = stub_profiles(monkeypatch)
    run = tmp_path / "blocked"
    with monkeypatch.context() as context:
        call = Mock(side_effect=AssertionError("unexpected seat call"))
        context.setattr(Engine, "_call", call)
        assert launch(job_raw, run, hub) == 3
        call.assert_not_called()
    check.assert_not_called()
    issue, = read(run / "issue_ups.json")
    reason = f"blocked: {role_name} has no effort (the preset or job input must supply it)"
    assert (issue["kind"], issue["reason"], issue["milestone"], issue["round"]) == ("blocked", reason, None, 0)
    if replacement:
        assert "replacement" in issue["decision_needed"]
    assert f"**Failure:** {reason}" in (run / "ESCALATION.md").read_text(encoding="utf-8")
    assert not (run / "calls").exists()

    assignment["effort"] = "medium"
    scenario(review_rounds_with_issue=0)
    corrected = tmp_path / "corrected"
    assert launch(job_raw, corrected, hub) == 0
    assert read(corrected / "audit_digest.json")["status"] == "finished"


@pytest.mark.parametrize("replacement", [False, True])
def test_ultracode_accepts_empty_effort(job_raw, tmp_path, hub, monkeypatch, scenario, replacement):
    assignment = vendor("reader", "claude")
    assignment.update(ultracode=True, effort="")
    if replacement:
        job_raw["roles"]["accuracy_reviewer"]["replacement"] = assignment
    else:
        job_raw["roles"]["source_checker"] = assignment
    stub_profiles(monkeypatch)
    scenario(review_rounds_with_issue=0)
    assert launch(job_raw, tmp_path / "run", hub) == 0
    ultra = Role("source_checker", "reader", "claude", "fixture", extra={"ultracode": True})
    assert "--effort" not in seats.build_argv(ultra, tmp_path / "out.md")


@pytest.mark.parametrize("name", ["claude", "codex"])
@pytest.mark.parametrize("effort", ["", " \t", None])
def test_build_argv_refuses_empty_ordinary_effort(tmp_path, monkeypatch, name, effort):
    resolve = Mock(side_effect=AssertionError("unexpected executable lookup"))
    monkeypatch.setattr(preflight, "resolve_application", resolve)
    role = Role("accuracy_reviewer", "reader", name, "fixture", effort)
    with pytest.raises(preflight.PreflightError, match="has no effort"):
        seats.build_argv(role, tmp_path / "out.md")
    resolve.assert_not_called()
