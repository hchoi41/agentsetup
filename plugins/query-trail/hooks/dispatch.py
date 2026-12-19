"""Run the existing checks only for an explicitly bound host session (spec 1.5)."""
from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scripts")]

import _hooklib as hl  # noqa: E402
from lib import session_scope as scope  # noqa: E402

EVENTS = {"gate.py": "PreToolUse", "edit_guard.py": "PreToolUse",
          "csv_check.py": "PostToolUse", "stop_check.py": "Stop"}


# CLI entry points that import lib.bq. The activation test discovers the imports
# independently and submits each script to this dispatcher, without executing SQL.
CLIENT_SCRIPTS = r"(?:contract_check|pin_plan|preflight|run_steps|split|warehouse_jobs)"
WAREHOUSE_CLI = re.compile(
    rf"(?i)(?<![\w-]){CLIENT_SCRIPTS}\.py\b"
    rf"|(?:^|\s)-m\s+[\x22']?(?:scripts\.)?{CLIENT_SCRIPTS}\b"
)


RUN_ARGUMENT = re.compile(
    r"""(?:^|\s)--run-dir(?:=|\s+)(?:"([^"\r\n]+)"|'([^'\r\n]+)'|([^\s"';&|<>]+))(?=$|[\s;&|<>])"""
)


# A state command records the client name in its final quoted error message.
# Do not treat that text as a request to start another client. Restrict this
# to the final literal reason. Initial commands and other flags remain visible,
# and trailing commands or interpolations prevent this match.
RECORDED_FAILURE = re.compile(
    r"""(?:^|[\\/\s"'])state\.py["']?\s+--state(?:=|\s+)"""
    r"""(?:"[^"\r\n]+"|'[^'\r\n]+'|[^\s"';&|<>]+)\s+set\s+--blocked(?:=|\s+)"""
    r"""(?P<reason>"[\w.-]+\.py exit [124]:[^"\r\n$\x60]*(?<!\\)"|'[\w.-]+\.py exit [124]:[^'\r\n]*')\s*\Z""",
    re.I,
)


def policy_input(payload: dict) -> dict:
    """Remove the literal diagnostic from the parser's copy only."""
    inputs = payload.get("tool_input") or {}
    command = inputs.get("command")
    match = RECORDED_FAILURE.search(command) if isinstance(command, str) else None
    if not match:
        return payload
    checked = command[:match.start("reason")] + '"recorded failure"'
    return {**payload, "tool_input": {**inputs, "command": checked}}


def check_run_argument(command: str, run: Path) -> None:
    """Check the destination even if the CLI was named via a variable or -m."""
    matches = RUN_ARGUMENT.findall(command)
    if (len(matches) != 1 or command.count("--run-dir") != 1
            or len(WAREHOUSE_CLI.findall(command)) != 1):
        hl.deny("Use one warehouse script per tool call with one explicit --run-dir path.")
    value = hl.run_argument(next(part for part in matches[0] if part))
    if not Path(value).is_absolute() or not hl.same_run(Path(value), run):
        hl.deny("This is not the active run. Use the full path printed by run_init.py for --run-dir.")


def is_check(payload: dict) -> bool:
    """A successful, separate shell call to session.py check proves the gate ran."""
    if payload.get("tool_name") not in ("Bash", "PowerShell"):
        return False
    cmd = (payload.get("tool_input") or {}).get("command")
    return isinstance(cmd, str) and re.search(
        r"""(?:^|[\\/\s"'])session\.py["']?\s+["']?check["']?(?:\s|$)""", cmd, re.I
    ) is not None


def main(handler: str) -> None:
    if handler not in EVENTS:
        hl.deny("Unknown Query Trail handler.")
    payload = hl.read_payload()
    sid = payload.get("session_id")
    if not sid or payload.get("hook_event_name") != EVENTS[handler]:
        return
    try:
        scope.session_key(sid)
    except scope.ScopeError:
        return
    snapshot = None
    try:
        snapshot = scope.binding_bytes(sid)
        if snapshot is None:
            return
        record = scope.lookup(sid, snapshot=snapshot)
        if not record:
            return
        run = Path(record["run_dir"])
        shell = handler == "gate.py" and payload.get("tool_name") in ("Bash", "PowerShell")
        if shell:
            payload = policy_input(payload)
        hl.bind_session(payload, run)
        if shell:
            command = (payload.get("tool_input") or {}).get("command")
            if isinstance(command, str) and WAREHOUSE_CLI.search(command):
                try:
                    scope.require_checked(sid, record, expected=snapshot)
                except scope.ScopeError as exc:
                    hl.deny(str(exc))
                check_run_argument(command, run)
        policy = importlib.import_module(handler[:-3])
        if handler == "stop_check.py":
            # A gate may change while Stop runs. Use the same decision for the
            # host response and this activation's lifetime.
            if policy.allow_stop():
                scope.deactivate(sid, expected=snapshot)
            return
        try:
            policy.main()
        except SystemExit as result:
            if result.code in (None, 0) and handler == "gate.py" and is_check(payload):
                scope.mark_seen(sid, record, expected=snapshot)
            raise
    except Exception as exc:
        if handler == "stop_check.py":
            if snapshot is not None:
                try:
                    scope.deactivate(sid, expected=snapshot)
                except (OSError, scope.ScopeError) as error:
                    print(f"Could not detach Query Trail ({error}).", file=sys.stderr)
            print(f"Query Trail Stop check failed ({exc}).", file=sys.stderr)
            return
        message = (f"Query Trail check failed ({exc}). To detach, run session.py deactivate "
                   f"--session-id {sid} in a separate terminal with the same QT_HOME.")
        if EVENTS[handler] == "PreToolUse":
            hl.deny(message)
        print(message, file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) == 2 else "")
