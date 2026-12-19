"""Regression checks for Windows Codex hook commands. No user installation is involved."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import venv

import pytest

from lib import modelfolder

HOOKS = Path(__file__).resolve().parents[4] / "hooks"
pytestmark = pytest.mark.skipif(not (HOOKS / "hooks.json").is_file(), reason="skill without plugin")


def commands():
    data = json.loads((HOOKS / "hooks.json").read_text(encoding="utf-8"))
    for event, groups in data["hooks"].items():
        for group in groups:
            for handler in group["hooks"]:
                yield event, handler


def test_windows_commands_keep_the_original_handler_and_python_flags():
    expected = [("PreToolUse", "contract_gate"), ("PreToolUse", "raw_guard"),
                ("PostToolUse", "audit_on_write"), ("PostToolUseFailure", "audit_on_write"),
                ("Stop", "finish_check")]
    launcher = (HOOKS / "run_windows.cmd").read_text(encoding="ascii")
    assert '-I -X utf8 -B -c "%bootstrap%" "%~dp0run_windows.py" "%handler%"' in launcher
    names = []
    for event, handler in commands():
        match = re.fullmatch(
            r'& "\$\{CLAUDE_PLUGIN_ROOT\}/hooks/run_windows\.cmd" ([a-z_]+)\.py; exit \$LASTEXITCODE',
            handler["commandWindows"],
        )
        assert match
        name = match.group(1)
        assert '/hooks/' + name + '.py" || ' in handler["command"]
        assert name + ".py" in launcher and (HOOKS / (name + ".py")).is_file()
        names.append((event, name))
    assert sorted(names) == sorted(expected)


@pytest.mark.skipif(os.name != "nt", reason="native Windows shell")
@pytest.mark.parametrize("shell", ["powershell.exe", "pwsh.exe"])
@pytest.mark.parametrize("tool,handler,blocked,reason", [
    ("Bash", "contract_gate", "echo 'SELECT 1' > queries/orders.sql", "contract gate"),
    ("Bash", "raw_guard", "cp new.csv raw/sales.csv", "raw-sheet guard"),
    ("PowerShell", "contract_gate", "Set-Content -Path queries/orders.sql -Value 'SELECT 1'", "contract gate"),
    ("PowerShell", "raw_guard", "Copy-Item new.csv raw/sales.csv", "raw-sheet guard"),
])
def test_powershell_preserves_refusals_and_allows_a_read(tmp_path, shell, tool, handler, blocked, reason):
    exe = shutil.which(shell)
    if not exe:
        pytest.skip("shell unavailable")
    model = tmp_path / "model with spaces"
    modelfolder.init_model(model, name="hook_check")
    selected, = [h["commandWindows"] for event, h in commands()
                 if event == "PreToolUse" and handler + ".py" in h["commandWindows"]]
    # Exercise the shipped command even on hosts without a native exit-code wrapper.
    path = str(HOOKS.parent).replace('`', '``').replace('$', '`$')
    cmd = selected.replace("${CLAUDE_PLUGIN_ROOT}", path)
    for input_text, want in [("Get-Location", 0), (blocked, 2)]:
        payload = {"cwd": str(model), "hook_event_name": "PreToolUse",
                   "tool_name": tool, "tool_input": {"command": input_text}}
        run = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", cmd],
                             cwd=model, input=json.dumps(payload).encode(),
                             capture_output=True, timeout=20)
        assert run.returncode == want, run.stderr
        assert reason.encode() in run.stderr if want else not (run.stderr or run.stdout)
    assert not (model / "queries" / "orders.sql").exists()
    assert not (model / "raw" / "sales.csv").exists()


def test_batch_file_has_only_crlf_ends():
    raw = (HOOKS / "run_windows.cmd").read_bytes()
    assert raw.endswith(b"\r\n") and b"\n" not in raw.replace(b"\r\n", b"")
    assert b"\r" not in raw.replace(b"\r\n", b"")


@pytest.mark.skipif(os.name != "nt", reason="native Windows shell")
@pytest.mark.parametrize("failure", [
    "no_runtime", "missing_handler", "missing_import", "syntax_error", "runner_syntax", "runner_import"
])
def test_startup_errors_only_warn_in_models(tmp_path, failure):
    # Use the real batch file in a private copy. The bare handler cannot import
    # _hooklib, which exits 3 before consuming the event on stdin.
    hooks = tmp_path / "plugin with spaces" / "hooks"
    hooks.mkdir(parents=True)
    shutil.copyfile(HOOKS / "run_windows.cmd", hooks / "run_windows.cmd")
    shutil.copyfile(HOOKS / "run_windows.py", hooks / "run_windows.py")
    if failure in ("runner_syntax", "runner_import"):
        source = "if :\n" if failure == "runner_syntax" else "raise ImportError('no module')\n"
        (hooks / "run_windows.py").write_text(source, encoding="ascii")
    if failure == "syntax_error":
        (hooks / "contract_gate.py").write_text("if :\n", encoding="ascii")
    elif failure != "missing_handler":
        shutil.copyfile(HOOKS / "contract_gate.py", hooks / "contract_gate.py")
    env = os.environ.copy()
    if failure == "no_runtime":
        env["PATH"] = str(tmp_path / "empty")
    model = tmp_path / "테스트 model"
    nested = model / "nested"
    nested.mkdir(parents=True)
    (model / "rotm_model.json").write_text("{}", encoding="utf-8")
    cases = [
        (tmp_path, {"cwd": str(tmp_path)}, 0),
        (nested, {}, 1),
        (tmp_path, {"cwd": str(nested)}, 1),
        (tmp_path, {"cwd": str(tmp_path), "tool_input": {"file_path": str(nested.relative_to(tmp_path) / "input.csv")}}, 1),
        (tmp_path, {"cwd": "/" + nested.drive[:1].lower() + nested.as_posix()[2:]}, 1),
        (tmp_path, {"tool_input": {"file_path": str(nested / "uncreated.csv")}}, 1),
        (tmp_path, {"tool_input": {"notebook_path": str(nested / "analysis.ipynb")}}, 1),
    ]
    if failure == "no_runtime" and len(nested.drive) == 2:
        for prefix in ("/mnt/", "/cygdrive/"):
            alias = prefix + nested.drive[0].lower() + nested.as_posix()[2:]
            cases.append((tmp_path, {"cwd": alias}, 1))
            cases.append((tmp_path, {"tool_input": {"file_path": alias + "/test.csv"}}, 1))
        # The event's cwd can be the drive root and the filename relative to that root.
        cases.append((tmp_path, {"cwd": "/" + nested.drive[0],
                                 "tool_input": {"file_path": nested.as_posix()[3:] + "/a.csv"}}, 1))
    shell = str(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe")
    for cwd, event, expected in cases:
        run = subprocess.run([shell, "/d", "/c", str(hooks / "run_windows.cmd"), "contract_gate.py"],
                             cwd=cwd, env=env, input=json.dumps(event, ensure_ascii=False).encode("utf-8"),
                             capture_output=True, timeout=20)
        assert run.returncode == expected and not run.stdout, run.stderr
        if expected:
            assert len(run.stderr.splitlines()) == 1
            assert b"could not run" in run.stderr and b"let through" in run.stderr
            if failure in ("missing_import", "runner_syntax", "runner_import"):
                assert b"Python exit 3" in run.stderr
        else:
            assert not run.stderr


@pytest.mark.skipif(os.name != "nt", reason="native Windows shell")
@pytest.mark.parametrize("status", [0, 1, 2])
def test_started_handler_code_is_preserved(tmp_path, status):
    cmd = tmp_path / "run_windows.cmd"
    shutil.copyfile(HOOKS / cmd.name, cmd)
    shutil.copyfile(HOOKS / "run_windows.py", tmp_path / "run_windows.py")
    (tmp_path / "contract_gate.py").write_text(
        "import sys\nassert sys.stdin.read() == 'event'\nraise SystemExit(" + str(status) + ")\n",
        encoding="ascii")
    shell = str(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe")
    run = subprocess.run([shell, "/d", "/c", str(cmd), "contract_gate.py"], cwd=tmp_path,
                         input=b"event", capture_output=True, timeout=20)
    assert run.returncode == status and not (run.stdout or run.stderr)


@pytest.mark.skipif(os.name != "nt" or sys.version_info < (3, 11), reason="Windows Python 3.11+")
def test_windowsapps_interpreter_is_probed_instead_of_ignored(tmp_path):
    # Simulate a functional Microsoft Store alias without installing a Store app.
    local = tmp_path / "local"
    prefix = local / "Microsoft"
    venv.EnvBuilder(with_pip=False).create(prefix)
    apps = prefix / "WindowsApps"
    apps.mkdir()
    shutil.copyfile(prefix / "Scripts/python.exe", apps / "python.exe")
    env = dict(os.environ, LOCALAPPDATA=str(local), PATH=str(apps))
    cmd = tmp_path / "run_windows.cmd"
    for item in ("run_windows.cmd", "run_windows.py"):
        shutil.copyfile(HOOKS / item, tmp_path / item)
    (tmp_path / "contract_gate.py").write_text(
        "import sys\nassert sys.stdin.read() == 'event'\nraise SystemExit(2)\n", encoding="ascii")
    shell = str(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe")
    run = subprocess.run([shell, "/d", "/c", str(cmd), "contract_gate.py"], cwd=tmp_path,
                         env=env, input=b"event", capture_output=True, timeout=20)
    assert run.returncode == 2 and not (run.stderr or run.stdout)


@pytest.mark.skipif(os.name != "nt", reason="native Windows shell")
@pytest.mark.parametrize("inside", [False, True])
def test_direct_failure_exit_is_not_reported_twice(tmp_path, inside):
    # The shared hook runner uses os._exit, bypassing SystemExit on internal errors.
    for item in ("run_windows.cmd", "run_windows.py"):
        shutil.copyfile(HOOKS / item, tmp_path / item)
    if inside:
        (tmp_path / "rotm_model.json").write_text("{}", encoding="ascii")
    script = ("import os, sys\nsys.stdin.read()\n"
              "sys.stderr.write('warning\\n')\nsys.stderr.flush()\nos._exit(1)\n"
              if inside else "import os\nos._exit(0)\n")
    (tmp_path / "contract_gate.py").write_text(script, encoding="ascii")
    shell = str(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe")
    run = subprocess.run([shell, "/d", "/c", str(tmp_path / "run_windows.cmd"), "contract_gate.py"],
                         cwd=tmp_path, input=b"{}", capture_output=True, timeout=20)
    assert run.returncode == int(inside) and not run.stdout
    assert run.stderr.splitlines() == ([b"warning"] if inside else [])
