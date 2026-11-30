"""Exercise real PowerShell process status and the installer guard through the runner."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tikitaka import selection
from tikitaka.__main__ import main
from tikitaka.config import validate_job


@pytest.fixture
def guard_installation(tmp_path, monkeypatch):
    source = os.environ.get("TIKITAKA_TEST_SELECTION_GUARD")
    if not source:
        pytest.skip("set TIKITAKA_TEST_SELECTION_GUARD to the real Assert-AgentCliSelection.ps1")
    if shutil.which("pwsh") is None:
        pytest.skip("the real selection guard requires pwsh on PATH")
    if not Path(source).is_file():
        pytest.fail(f"TIKITAKA_TEST_SELECTION_GUARD is not a file: {source}")

    root = tmp_path / "installer's copy"
    hub = tmp_path / "user’s separate hub"
    guard = root / "scripts" / "Assert-AgentCliSelection.ps1"
    guard.parent.mkdir(parents=True)
    shutil.copyfile(source, guard)
    (root / "00.ABOUT").mkdir()
    hub.mkdir()
    monkeypatch.setattr(selection, "INSTALLATION_ROOT", root)
    return root, hub


@pytest.mark.parametrize(("selected", "required", "refusal"), [
    (["codex"], ["codex"], None),
    (["codex", "claude"], ["claude", "codex"], None),
    (["codex"], ["claude"], "Job requires CLI 'claude'"),
    (["codex"], [], None),
    ([], [], "Agent CLI selection is none"),
], ids=["one-cli", "both-clis", "unselected-cli", "empty-requirements", "none"])
def test_real_selection_guard(job_raw, guard_installation, selected, required, refusal, tmp_path, capsys):
    root, hub = guard_installation
    state = {"schema_version": 1, "selection_state": "selected" if selected else "none",
             "selected_agents": selected}
    (root / "00.ABOUT" / "AGENT_CLI_SETUP.json").write_text(json.dumps(state), encoding="utf-8")
    for role_name, cli in zip(("builder", "judge"), required):
        job_raw["roles"][role_name].update(cli=cli, profile=cli, model="fixture", effort="medium")
    job = validate_job(job_raw)
    if refusal is None:
        assert selection.check(job, hub).endswith(" exited 0")
        return

    # Independent invocation. Environment values avoid interpolating either quoted fixture path.
    guard = root / "scripts" / "Assert-AgentCliSelection.ps1"
    env = {**os.environ, "TEST_GUARD": str(guard), "TEST_ROOT": str(root), "TEST_HUB": str(hub),
           "TEST_REQUIRED": json.dumps(required)}
    direct = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command",
         "$required = @(ConvertFrom-Json -InputObject $env:TEST_REQUIRED); "
         "& $env:TEST_GUARD -InstallationRoot $env:TEST_ROOT -HubRoot $env:TEST_HUB "
         "-RequiredClis $required; exit $LASTEXITCODE"],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
    )
    assert direct.returncode != 0 and refusal in direct.stdout
    with pytest.raises(selection.SelectionError) as error:
        selection.check(job, hub)
    assert error.value.returncode == direct.returncode
    summary = f"Agent CLI selection guard {guard} exited {direct.returncode}"
    assert summary in str(error.value) and refusal in str(error.value)

    config = tmp_path / "job.json"
    run = tmp_path / "run"
    config.write_text(json.dumps(job_raw), encoding="utf-8")
    assert main(["run", "--config", str(config), "--hub", str(hub), "--run-dir", str(run)]) == direct.returncode
    assert refusal in capsys.readouterr().out
    failure, = [line for line in (run / "process.md").read_text(encoding="utf-8").splitlines()
                if "PREFLIGHT FAILED" in line]
    assert summary in failure and refusal in failure
    assert not (run / "calls").exists()


PARAMS = "param($InstallationRoot, $HubRoot, [string[]]$RequiredClis)\n"


@pytest.mark.parametrize(("script", "expected"), [
    (PARAMS + "Write-Output 'selection refused by fixture'\nexit 37", 37),
    (PARAMS + "throw 'fixture threw'", 1),
    ("param([int]$InstallationRoot, $HubRoot, [string[]]$RequiredClis)\n'bound'", 1),
    (PARAMS + "if (", 1),
    (PARAMS + "Write-Output 'allowed'", 0),
    (PARAMS + "pwsh -NoProfile -NonInteractive -Command 'exit 23'\n"
              "if ($LASTEXITCODE -ne 23) { throw 'native fixture failed to run' }\nWrite-Output 'allowed'", 0),
], ids=["explicit-exit", "throw", "parameter-binding", "syntax", "normal", "native-failure-then-normal"])
def test_script_exit_code_survives_pwsh_command(job_raw, tmp_path, monkeypatch, script, expected):
    if shutil.which("pwsh") is None:
        pytest.skip("requires pwsh on PATH")
    root = tmp_path / "installation"
    guard = root / "scripts" / "Assert-AgentCliSelection.ps1"
    guard.parent.mkdir(parents=True)
    guard.write_text(script, encoding="utf-8")
    monkeypatch.setattr(selection, "INSTALLATION_ROOT", root)
    env = {**os.environ, "TEST_GUARD": str(guard), "TEST_ROOT": str(root), "TEST_HUB": str(tmp_path)}
    direct = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command",
         "& $env:TEST_GUARD -InstallationRoot $env:TEST_ROOT -HubRoot $env:TEST_HUB -RequiredClis @()"],
        capture_output=True, env=env,
    )
    job = validate_job(job_raw)
    if expected == 0:
        assert selection.check(job, tmp_path).endswith(" exited 0")
        status = 0
    else:
        with pytest.raises(selection.SelectionError) as error:
            selection.check(job, tmp_path)
        status = error.value.returncode
        assert status != 0
        if expected == 37:
            file_run = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", str(guard)],
                                      capture_output=True)
            assert status == file_run.returncode == 37
            assert "exited 37" in str(error.value) and "selection refused by fixture" in str(error.value)
    assert status == expected
    assert (direct.returncode == 0) == (status == 0)
