"""Session-local Query Trail activation for the on-demand hooks (spec 1.5).

A run belongs to a host session only by explicit activation. The old global pointer
never grants a binding. Proof of dispatch is unique to one activation, including resumes.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hooks"))
import _hooklib as hl  # noqa: E402


class ScopeError(ValueError):
    """The caller must resolve an ambiguous or inactive session before proceeding."""


def require_absolute_home() -> None:
    if not hl.qt_home().is_absolute():
        raise ScopeError("QT_HOME must be an absolute directory shared by your shell and hooks.")


def session_key(session_id: str) -> str:
    if not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,180}", session_id):
        raise ScopeError("Missing or invalid host session id. Start /query-trail:run in the current session.")
    return hashlib.sha256(session_id.encode("ascii")).hexdigest()


def binding_path(session_id: str) -> Path:
    return hl.qt_home() / "sessions" / (session_key(session_id) + ".json")


def lookup(session_id: str, *, validate_run: bool = True) -> dict | None:
    path = binding_path(session_id)
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    try:
        record = json.loads(raw)
        if (record["session"] != path.stem or not Path(record["run_dir"]).is_absolute()
                or not re.fullmatch("[a-f0-9]{32}", record["nonce"])):
            raise ValueError
        if not validate_run:
            return record
        st = hl.run_state(Path(record["run_dir"]))
        if not st or st["run_id"] != record["run_id"]:
            raise ValueError
    except (KeyError, TypeError, ValueError) as exc:
        raise ScopeError("Session binding or run state changed. Deactivate this session and resume explicitly.") from exc
    return record


def receipt(record: dict) -> Path:
    return hl.qt_home() / "sessions" / (record["nonce"] + ".seen")


def activate(session_id: str, run_dir: Path) -> None:
    run_dir = run_dir.resolve()
    st = hl.run_state(run_dir)
    if not st:
        raise ScopeError("Run folder has no valid run state.")
    config = run_dir / "run_config.json"
    if config.is_file():
        cfg = hl.read_json(config)
        plugin = hl.read_json(hl.PLUGIN_ROOT / ".claude-plugin" / "plugin.json")
        if not isinstance(cfg, dict) or not isinstance(plugin, dict):
            raise ScopeError("Unreadable run config or plugin manifest.")
        if cfg.get("plugin_version") and cfg["plugin_version"] != plugin.get("version"):
            raise ScopeError("Run created with another plugin version. Preserve it and start a new run.")
    path = binding_path(session_id)
    previous = lookup(session_id)
    if previous and Path(previous["run_dir"]) != run_dir:
        raise ScopeError("A different run is active in this session. Pause it before switching.")
    record = dict(session=path.stem, run_dir=str(run_dir), run_id=st["run_id"], nonce=uuid.uuid4().hex)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if previous:
        tmp = path.with_suffix("." + record["nonce"] + ".tmp")
        try:
            with tmp.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(record) + "\n")
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
        receipt(previous).unlink(missing_ok=True)
    else:
        # Never silently replace another concurrently starting run.
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(record) + "\n")


def mark_seen(record: dict) -> None:
    marker = receipt(record)
    if not marker.exists():
        marker.touch()


def check(session_id: str, run_dir: Path) -> None:
    record = lookup(session_id)
    if not record or Path(record["run_dir"]) != run_dir.resolve():
        raise ScopeError("No matching run in this session. Invoke Query Trail explicitly.")
    if not receipt(record).is_file():
        raise ScopeError("No PreToolUse dispatch observed since activation. Stop before using the warehouse.")


def deactivate(session_id: str) -> None:
    path = binding_path(session_id)
    try:
        record = lookup(session_id, validate_run=False)
    except (ScopeError, OSError):
        record = None  # A damaged or moved run must still be detachable.
    path.unlink(missing_ok=True)
    if record:
        receipt(record).unlink(missing_ok=True)
