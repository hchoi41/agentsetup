"""Exercise the installed PowerShell selection guard through the engine's selection check."""
import json
import os
import shutil
from pathlib import Path

import pytest

from tikitaka import selection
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
def test_real_selection_guard(job_raw, guard_installation, selected, required, refusal):
    root, hub = guard_installation
    state = {"schema_version": 1, "selection_state": "selected" if selected else "none",
             "selected_agents": selected}
    (root / "00.ABOUT" / "AGENT_CLI_SETUP.json").write_text(json.dumps(state), encoding="utf-8")
    for role_name, cli in zip(("builder", "judge"), required):
        job_raw["roles"][role_name].update(cli=cli, profile=cli, model="fixture", effort="medium")
    job = validate_job(job_raw)

    if refusal is None:
        assert selection.check(job, hub).endswith(" exited 0")
    else:
        with pytest.raises(selection.SelectionError) as error:
            selection.check(job, hub)
        assert refusal in str(error.value)
