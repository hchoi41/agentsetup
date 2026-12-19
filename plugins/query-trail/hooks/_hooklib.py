"""Shared helpers for the query-trail hooks (design spec v1 section 1.5; T14 Windows findings).

Stdlib only, so any Python 3.10+ runs them (the hooks never import duckdb or the BigQuery client).
Hook stdout on Windows is cp1252 (T14 F11), so the run skill sets PYTHONUTF8=1 and -X utf8, and every
message here is ASCII anyway. PreToolUse exit 2 blocks the call and shows stderr to the model (T14 F4);
PostToolUse and Stop print a JSON decision on stdout and exit 0.

The installed plugin registers no global handlers. dispatch.py binds one validated session
and payload before invoking policy code. Only direct, legacy CLI checks use active_run.json.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
PHASES = tuple(f"P{i}" for i in range(12))
STATUSES = ("pending", "in_progress", "waiting_gate", "done", "failed")


_bound: tuple[dict[str, Any], Path] | None = None


def bind_session(payload: dict[str, Any], run: Path) -> None:
    """Provide this dispatch's payload and run to all policy modules in this process."""
    global _bound
    _bound = payload, run


def read_payload() -> dict[str, Any]:
    """The hook input JSON from stdin (UTF-8 bytes, T14 _common.read_input)."""
    if _bound is not None:
        return _bound[0]
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    try:
        data = json.loads(raw) if raw.strip() else {}
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


def deny(message: str) -> None:
    """Block a PreToolUse call: reason on stderr, exit 2."""
    sys.stderr.write("query-trail hook: BLOCKED: " + message + "\n")
    sys.stderr.flush()
    sys.exit(2)


def allow() -> None:
    """Let the call proceed."""
    sys.exit(0)


def qt_home() -> Path:
    """<QT_HOME> or %USERPROFILE%/.query-trail."""
    if os.environ.get("QT_HOME"):
        return Path(os.environ["QT_HOME"])
    return Path(os.environ.get("USERPROFILE") or os.environ.get("HOME") or str(Path.home())) / ".query-trail"


def active_run() -> Path | None:
    """The active run folder, or None (pointer missing, unreadable, or its folder has no run_state.json)."""
    if _bound is not None:
        return _bound[1]
    p = qt_home() / "active_run.json"
    try:
        rd = Path(json.loads(p.read_text(encoding="utf-8-sig"))["run_dir"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return rd if (rd / "run_state.json").is_file() else None


def run_state(run_dir: Path) -> dict[str, Any] | None:
    """run_state.json when present and well formed (the same fields lib.state validates), else None."""
    try:
        st = json.loads((Path(run_dir) / "run_state.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if not isinstance(st, dict) or not st.get("run_id") or st.get("phase") not in PHASES \
            or st.get("phase_status") not in STATUSES:
        return None
    return st


def load_allowlist() -> dict[str, Any]:
    """config/allowlist.json of this plugin."""
    return json.loads((PLUGIN_ROOT / "config" / "allowlist.json").read_text(encoding="utf-8"))


def run_argument(value: str) -> str:
    """Resolve the documented RUN placeholder from the bound host, never a shell expression."""
    if _bound is not None and value in ("$RUN", "${RUN}", "$env:RUN"):
        return os.environ.get("RUN", "")
    return value


def other_share(candidate: Path, active: Path) -> bool:
    return candidate.drive.startswith("\\\\") and Path(candidate.anchor) != Path(active.anchor)


def same_run(candidate: Path, active: Path) -> bool:
    """Match the folder captured at activation, including a local alias of it."""
    if _bound is None:
        # A legacy active_run.json may contain the original, unresolvable spelling.
        return norm(candidate) == norm(active)
    # Do not resolve an unrelated UNC share just to reject a command.
    if other_share(candidate, active):
        return False
    try:
        # Only resolve the argument. The captured path is already canonical.
        return candidate.resolve(strict=True) == active
    except (OSError, RuntimeError, ValueError):
        return False


def same_state_file(candidate: Path, run: Path) -> bool:
    """The bound run has exactly one state file. Never follow a replacement at that path."""
    if other_share(candidate, run):
        return False
    try:
        return candidate.resolve(strict=True) == run / "run_state.json"
    except (OSError, RuntimeError, ValueError):
        return False


def bound_state_argument(value: str, cwd: str | None) -> bool:
    if _bound is None:
        return True
    path = Path(value)
    parent = run_argument(str(path.parent))
    if not parent:
        return False
    path = Path(parent) / path.name
    if not path.is_absolute():
        path = Path(cwd or Path.cwd()) / path
    return same_state_file(path, _bound[1])


def resolve(path: str, cwd: str | None) -> Path:
    """Absolute, normalised path of a tool path argument (relative paths against the payload cwd)."""
    p = Path(path)
    if not p.is_absolute():
        p = Path(cwd or os.getcwd()) / p
    return Path(os.path.normcase(os.path.abspath(str(p))))


def norm(p: Path) -> Path:
    """Normalised absolute path for comparisons (case-insensitive on Windows)."""
    return Path(os.path.normcase(os.path.abspath(str(p))))


def inside(child: Path, parent: Path) -> bool:
    """True when `child` is `parent` or below it."""
    c, p = norm(child), norm(parent)
    return c == p or p in c.parents


def edit_targets(raw: str, cwd: str | None) -> tuple[Path, ...]:
    """Check the requested name and its destination under the same run rules."""
    name = resolve(raw, cwd)
    if _bound is None:
        return (name,)
    active = _bound[1]
    requested = Path(raw)
    if not requested.is_absolute():
        requested = Path(cwd or Path.cwd()) / requested
    if other_share(requested, active):
        deny("The edit targets a different share from the active run.")
    try:
        # Allow new files while resolving existing directory links.
        physical = requested.resolve()
    except (OSError, RuntimeError, ValueError):
        deny("Cannot resolve the edit destination during a Query Trail run.")
    if physical == name:
        return (name,)
    if inside(physical, active) and not inside(name, active):
        for parent in name.parents:
            if same_run(parent, active):
                name = active / name.relative_to(parent)
                break
    # Keep both checks. A link cannot rename a protected file to notes.md,
    # nor can it make a protected name writable by pointing at notes.md.
    return (physical, name)


def run_root_of(path: Path) -> Path | None:
    """The nearest ancestor folder holding a run_state.json."""
    for d in [path.parent, *path.parent.parents]:
        if (d / "run_state.json").is_file():
            return d
    return None


def read_json(path: Path) -> Any:
    """JSON or None."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
