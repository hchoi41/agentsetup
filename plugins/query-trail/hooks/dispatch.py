"""Run the existing checks only for an explicitly bound host session (spec 1.5)."""
from __future__ import annotations

import importlib
import re
import shlex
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
    rf"(?i)(?:.*[\\/])?{CLIENT_SCRIPTS}\.py|-m (?:scripts\.)?{CLIENT_SCRIPTS}"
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


def _literal_cat(command: str) -> bool:
    """Recognize only a standalone Bash cat with one quoted here-document."""
    head, sep, body = command.partition("\n")
    if not sep or "\r" in command:
        return False
    match = re.fullmatch(r"""[ \t]*cat[ \t]*<<(-?)[ \t]*(['"])([A-Za-z_]\w*)\2[ \t]*""", head)
    if not match:
        return False
    lines = body.rstrip("\n").split("\n")
    if match[1]:
        lines = [line.lstrip("\t") for line in lines]
    # The FIRST delimiter must close the entire command. A second matching
    # line after a real command cannot turn that command into display text.
    return lines[-1] == match[3] and match[3] not in lines[:-1]


def policy_input(payload: dict) -> dict:
    """Remove literal display text and recorded diagnostics from the parser's copy only."""
    inputs = payload.get("tool_input") or {}
    command = inputs.get("command")
    if not isinstance(command, str):
        return payload
    if payload.get("tool_name") == "Bash" and _literal_cat(command):
        return {**payload, "tool_input": {**inputs, "command": "cat"}}
    match = RECORDED_FAILURE.search(command)
    if not match:
        return payload
    checked = command[:match.start("reason")] + '"recorded failure"'
    return {**payload, "tool_input": {**inputs, "command": checked}}


def check_run_argument(args: list[str], run: Path) -> None:
    """Validate the one run argument belonging to this client invocation."""
    values = []
    for i, arg in enumerate(args):
        if arg == "--run-dir":
            values.append(args[i + 1] if i + 1 < len(args) else "")
        elif arg.startswith("--run-dir="):
            values.append(arg.partition("=")[2])
    if len(values) != 1 or not values[0]:
        hl.deny("Use one warehouse script per tool call with one explicit --run-dir path.")
    value = hl.run_argument(values[0])
    if not Path(value).is_absolute() or not hl.same_run(Path(value), run):
        hl.deny("This is not the active run. Use the full path printed by run_init.py for --run-dir.")


def is_check(payload: dict, run: Path) -> bool:
    """Recognize one direct Python invocation of this plugin's session check."""
    tool = payload.get("tool_name")
    text = (payload.get("tool_input") or {}).get("command")
    if tool not in ("Bash", "PowerShell") or not isinstance(text, str):
        return False
    if any(c in text for c in ("\r", "\n", "\x60", "$(")):
        return False
    try:
        words = shlex.split(text)
    except ValueError:
        return False
    if tool == "PowerShell":
        if words[:1] == ["&"]:
            words.pop(0)
        elif text.lstrip().startswith(("'", '"', "$")):
            return False
    if not words:
        return False
    exe = words.pop(0)
    # Accept a Python executable or the interpreter variable from setup.
    name = re.split(r"[\\/]", exe)[-1]
    if name != exe and not Path(exe).is_absolute():
        return False
    if name.lower() in {"py", "py.exe"}:
        if words and re.fullmatch(r"-3(?:\.\d+)?", words[0]):
            words.pop(0)
    elif not re.fullmatch(r"python(?:3(?:\.\d+)?)?(?:\.exe)?", name, re.I):
        if not re.fullmatch(r"\$(?:Q[TC]_PY|\{Q[TC]_PY\}|env:Q[TC]_PY)", exe):
            return False
    while words and words[0].startswith("-"):
        if words[0] in ("-I", "-B", "-u", "-Xutf8"):
            words.pop(0)
        elif words[:2] == ["-X", "utf8"]:
            del words[:2]
        else:
            return False
    if len(words) < 3 or words[1] != "check":
        return False
    script = Path(words[0])
    if not script.is_absolute() or not hl.same_run(script, hl.PLUGIN_ROOT / "scripts" / "session.py"):
        return False
    del words[:2]
    options = {}
    while words:
        flag, equal, value = words.pop(0).partition("=")
        if flag not in ("--run-dir", "--session-id") or flag in options:
            return False
        if not equal:
            if not words:
                return False
            value = words.pop(0)
        options[flag] = value
    if options.get("--session-id", payload["session_id"]) != payload["session_id"]:
        return False
    target = Path(options.get("--run-dir", ""))
    return target.is_absolute() and hl.same_run(target, run)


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
        policy = importlib.import_module(handler[:-3])
        if shell:
            command = (payload.get("tool_input") or {}).get("command")
            if isinstance(command, str):
                scripts = policy.script_calls(command, payload["tool_name"] == "Bash")
                calls = [args for target, args in scripts if WAREHOUSE_CLI.fullmatch(target)]
                if calls:
                    # A recorded reason can *name* a client. Actually running
                    # one alongside a state update is a separate operation.
                    if any(re.search(r"(?i)(?:^|[\\/])state\.py$|^-m (?:scripts\.)?lib\.state$", target)
                           and "set" in args for target, args in scripts):
                        hl.deny("Record a state change separately from running a warehouse script.")
                    if len(calls) != 1:
                        hl.deny("Use one warehouse script per tool call.")
                    try:
                        scope.require_checked(sid, record, expected=snapshot)
                    except scope.ScopeError as exc:
                        hl.deny(str(exc))
                    check_run_argument(calls[0], run)
        # Loading a policy can take time. Verify immediately before applying
        # it and again before allowing a tool. Never hold the lock during I/O.
        scope.verify_dispatch(sid, expected=snapshot)
        if handler == "stop_check.py":
            # A gate may change while Stop runs. Use the same decision for the
            # host response and this activation's lifetime.
            if policy.allow_stop():
                scope.deactivate(sid, expected=snapshot)
            return
        try:
            policy.main()
        except SystemExit as result:
            if result.code in (None, 0):
                scope.verify_dispatch(sid, expected=snapshot)
                if shell and is_check(payload, run):
                    scope.mark_seen(sid, record, expected=snapshot)
            raise
        scope.verify_dispatch(sid, expected=snapshot)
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
