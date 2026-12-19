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
        hl.bind_session(payload, run)
        policy = importlib.import_module(handler[:-3])
        if handler == "stop_check.py":
            # A permitted Stop also ends the binding. A blocked Stop keeps the gate intact.
            if payload.get("stop_hook_active") or not policy.reason(run):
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
