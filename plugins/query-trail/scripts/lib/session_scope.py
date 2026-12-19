"""Session-local Query Trail activation for the on-demand hooks (spec 1.5).

A run belongs to a host session only by explicit activation. The old global pointer
never grants a binding. Proof of dispatch is unique to one activation, including resumes.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import uuid
from contextlib import contextmanager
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


def binding_bytes(session_id: str) -> bytes | None:
    """Capture one activation, even when its JSON needs recovery."""
    path = binding_path(session_id)
    try:
        return path.read_bytes()
    except FileNotFoundError:
        # A process may have stopped after reserving this session but before
        # publishing its binding. Only a truly idle session may skip the hooks.
        try:
            path.with_suffix(".claim").lstat()
        except FileNotFoundError:
            return None
        raise ScopeError("Activation is incomplete. Detach this session from a separate terminal "
                         "using the same QT_HOME, then activate it again.") from None


def lookup(session_id: str, *, snapshot: bytes | None = None) -> dict | None:
    path = binding_path(session_id)
    if snapshot is None:
        snapshot = binding_bytes(session_id)
    if snapshot is None:
        return None
    try:
        record = json.loads(snapshot.decode("utf-8"))
        if (record["session"] != path.stem or not Path(record["run_dir"]).is_absolute()
                or not re.fullmatch("[a-f0-9]{32}", record["nonce"])):
            raise ValueError
        owner = claim_path(Path(record["run_dir"]))
        if (not re.fullmatch("[a-f0-9]{32}", record["lease"]) or owner.is_symlink()
                or owner.read_text(encoding="ascii") != record["lease"]):
            raise ValueError
        st = hl.run_state(Path(record["run_dir"]))
        if not st or st["run_id"] != record["run_id"]:
            raise ValueError
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise ScopeError("Session binding or run state changed. Deactivate this session and resume explicitly.") from exc
    return record


def claim_path(run: Path) -> Path:
    """A sibling of the canonical run, shared even by different QT_HOMEs."""
    return run.with_name(f".{run.name}.query-trail-owner")


@contextmanager
def _file_lock(path: Path):
    # Retain the same file so new and waiting clients lock the same inode.
    # Closing the descriptor releases the OS lock even if a client terminates.
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ScopeError("Expected a regular Query Trail lock file.")
    with path.open("a+b") as handle:
        if sys.platform == "win32":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield


@contextmanager
def _change_lock():
    """Lock order is always home first, then at most one canonical run."""
    home = hl.qt_home()
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _file_lock(home / ".sessions.lock"):
        yield


@contextmanager
def _run_lock(run: Path):
    """Coordinate short local commits across homes. Never lock a warehouse query."""
    if not run.name or not run.is_absolute() or run.resolve() != run:
        raise ScopeError("Expected the original physical run folder.")
    with _file_lock(run.with_name(f".{run.name}.query-trail-lock")):
        if run.resolve() != run:
            raise ScopeError("Run folder changed while waiting to write.")
        yield


def _create(path: Path, text: str) -> None:
    stream = path.open("x", encoding="utf-8", newline="\n")
    try:
        with stream:
            stream.write(text)
    except OSError:
        path.unlink(missing_ok=True)
        raise


def _acquire(binding: Path, run: Path) -> str:
    """Reserve both the session and the run. Never replace another owner's claim."""
    lease = uuid.uuid4().hex
    recovery = binding.with_suffix(".claim")
    marker = claim_path(run)
    try:
        _create(recovery, json.dumps({"run_dir": str(run), "lease": lease}))
    except FileExistsError as exc:
        raise ScopeError("Session already reserved. Detach that session before activating again.") from exc
    try:
        _create(marker, lease)
    except OSError as exc:
        recovery.unlink(missing_ok=True)
        if isinstance(exc, FileExistsError):
            raise ScopeError("Another session owns this run. Pause it before resuming here.") from exc
        raise
    return lease


def _restore_owner(binding: Path) -> tuple[Path, str] | None:
    damaged = False
    valid_record = False
    for item in (binding, binding.with_suffix(".claim")):
        try:
            info = json.loads(item.read_text(encoding="utf-8"))
            run = Path(info["run_dir"])
            if (not run.is_absolute() or not re.fullmatch("[a-f0-9]{32}", info["lease"])
                    or (item == binding and info.get("session") != binding.stem)):
                raise ValueError
            marker = claim_path(run)
            valid_record = True
            # Even a well-formed token can be stale. Compare both independent
            # copies to the marker instead of trusting the first parseable file.
            if not marker.is_symlink() and marker.read_text(encoding="ascii") == info["lease"]:
                return run, info["lease"]
        except FileNotFoundError:
            continue
        except (KeyError, TypeError, ValueError):
            damaged = True
    if damaged and not valid_record:
        raise ScopeError("Cannot recover the session owner. Inspect both session files before resuming.")
    return None


def _drop_owner(binding: Path, run: Path, lease: str) -> None:
    """Called with both locks held, including during activation rollback."""
    marker = claim_path(run)
    binding.unlink(missing_ok=True)
    try:
        # Recheck the lease under the shared lock before removing the marker.
        if not marker.is_symlink() and marker.read_text(encoding="ascii") == lease:
            marker.unlink()
    except FileNotFoundError:
        pass
    binding.with_suffix(".claim").unlink(missing_ok=True)


def _release(binding: Path) -> None:
    owner = _restore_owner(binding)
    if owner:
        run, lease = owner
        with _run_lock(run):
            _drop_owner(binding, run, lease)
    else:
        # Only stale records in this home remain. Leave all run markers alone.
        binding.unlink(missing_ok=True)
        binding.with_suffix(".claim").unlink(missing_ok=True)


def receipt(record: dict) -> Path:
    return hl.qt_home() / "sessions" / (record["session"] + "." + record["nonce"] + ".seen")


def activate(session_id: str, run_dir: Path) -> None:
    with _change_lock():
        run_dir = run_dir.resolve()
        if not run_dir.is_dir():
            raise ScopeError("Run folder has no valid run state.")
        with _run_lock(run_dir):
            _activate(session_id, run_dir)


def _activate(session_id: str, run_dir: Path) -> None:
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
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    lease = previous["lease"] if previous else _acquire(path, run_dir)
    record = dict(session=path.stem, run_dir=str(run_dir), run_id=st["run_id"],
                  nonce=uuid.uuid4().hex, lease=lease)
    tmp = path.with_suffix("." + record["nonce"] + ".tmp")
    try:
        with tmp.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(record) + "\n")
        tmp.replace(path)
    except OSError:
        if not previous:
            _drop_owner(path, run_dir, lease)
        raise
    finally:
        tmp.unlink(missing_ok=True)
    if previous:
        receipt(previous).unlink(missing_ok=True)
        receipt(previous).with_suffix(".checked").unlink(missing_ok=True)


def verify_dispatch(session_id: str, *, expected: bytes) -> None:
    """A delayed hook must not use an ownership decision for an old activation."""
    with _change_lock():
        if binding_bytes(session_id) != expected or not lookup(session_id, snapshot=expected):
            raise ScopeError("Session changed during dispatch. Retry in the active session.")


def mark_seen(session_id: str, record: dict, *, expected: bytes) -> None:
    with _change_lock():
        if binding_bytes(session_id) == expected and not receipt(record).exists():
            _create(receipt(record), "")


def check(session_id: str, run_dir: Path) -> None:
    """Confirm the pre-tool receipt only after the actual CLI checks this session and run."""
    with _change_lock():
        record = lookup(session_id)
        if not record or Path(record["run_dir"]) != run_dir.resolve():
            raise ScopeError("No matching run in this session. Invoke Query Trail explicitly.")
        proof = receipt(record)
        if proof.is_symlink() or not proof.is_file():
            raise ScopeError("No PreToolUse dispatch observed since activation. Stop before using the warehouse.")
        checked = proof.with_suffix(".checked")
        if checked.is_symlink() or (checked.exists() and not checked.is_file()):
            raise ScopeError("Unexpected confirmation path. Inspect session files and reactivate this run.")
        if checked.exists():
            if checked.read_bytes() == record["nonce"].encode("ascii"):
                return
            # A process may have stopped after creating the file. Only this
            # activation's invalid confirmation can be replaced under the lock.
            checked.unlink()
        _create(checked, record["nonce"])


def require_checked(session_id: str, record: dict, *, expected: bytes) -> None:
    """A cancelled or failed check can leave a dispatch receipt, but no confirmation."""
    with _change_lock():
        proof = receipt(record)
        checked = proof.with_suffix(".checked")
        if (binding_bytes(session_id) != expected or proof.is_symlink() or not proof.is_file()
                or checked.is_symlink() or not checked.is_file()
                or checked.read_bytes() != record["nonce"].encode("ascii")):
            raise ScopeError("Run session.py check for this activation in a separate tool call first.")


def _bound_hosts():
    """Yield only explicit bindings for the current host identifiers."""
    for key in ("CODEX_THREAD_ID", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
        sid = os.environ.get(key)
        if not sid or not re.fullmatch(r"[A-Za-z0-9_-]{1,180}", sid):
            continue
        snapshot = binding_bytes(sid)
        if snapshot is None:
            continue
        record = lookup(sid, snapshot=snapshot)
        if not record:
            raise ScopeError("This is not the active run for the host session.")
        yield sid, record, snapshot


def _checked_directory(path: Path, record: dict) -> Path:
    run = Path(record["run_dir"])
    try:
        matches = not hl.other_share(path, run) and path.resolve(strict=True) == run
    except (OSError, ValueError, RuntimeError):
        matches = False
    if not matches:
        raise ScopeError("This is not the active run for the host session.")
    return run


def _expect_unclaimed(path: Path) -> Path:
    """Manual use still works on an unclaimed run without a host identifier."""
    try:
        path = path.resolve()
    except (ValueError, RuntimeError) as exc:
        raise ScopeError("Cannot verify this run folder.") from exc
    if not path.name:
        return path
    try:
        claim_path(path).lstat()
    except FileNotFoundError:
        return path
    raise ScopeError("This run is in use. Use the owning session and its QT_HOME or detach it first.")


Selection = tuple[Path, tuple[tuple[str, bytes], ...]]


def command_selection(path: Path) -> Selection:
    """Pin the inspected directory and each activation, including its unique nonce."""
    owners = []
    for sid, record, snapshot in _bound_hosts():
        path = _checked_directory(path, record)
        owners.append((sid, snapshot))
    if not owners:
        path = _expect_unclaimed(path)
    return path, tuple(owners)


def command_run_path(path: Path) -> Path:
    """Return the physical folder that passed the CLI session check."""
    return command_selection(path)[0]


@contextmanager
def local_update(selection: Selection):
    """A delayed decision or close may only commit for its original activation."""
    with _change_lock(), _run_lock(selection[0]):
        if command_selection(selection[0]) != selection:
            raise ScopeError("This run changed owners or was reactivated. Check the current request and retry.")
        yield


def check_warehouse_run(run_dir: Path) -> None:
    """Warehouse access additionally requires the current dispatch receipt."""
    bound = False
    for sid, record, snapshot in _bound_hosts():
        _checked_directory(run_dir, record)
        require_checked(sid, record, expected=snapshot)
        bound = True
    if not bound:
        # A shell can lose its host identifier while expanding the run argument.
        # Check the shared home as well as the target, even for an unclaimed target.
        _expect_unclaimed(run_dir)
        folder = hl.qt_home() / "sessions"
        try:
            active = any(re.fullmatch(r"[a-f0-9]{64}\.(?:json|claim)", f.name) for f in folder.iterdir())
        except FileNotFoundError:
            return
        if active:
            raise ScopeError("Missing active host identity. Keep the owning session ID and QT_HOME.")


def state_update_path(path: Path) -> Path:
    """A failure may need recording before any query. It still belongs to this run."""
    bound = False
    for _sid, record, _snapshot in _bound_hosts():
        run = Path(record["run_dir"])
        if not hl.same_state_file(path, run):
            raise ScopeError("Use the active run's run_state.json for state.py set.")
        path = run / "run_state.json"
        bound = True
    if not bound:
        path = _expect_unclaimed(path.parent) / path.name
        if path.is_symlink() or path.resolve() != path:
            raise ScopeError("Use the run's own state file, not a link.")
    return path


@contextmanager
def state_update(path: Path):
    """Keep the owner stable through the short local read, validation and write."""
    with _change_lock():
        # Locate the lock before checking ownership. A bound command must never
        # probe an unrelated share or create a lock next to a mistyped target.
        bound = next(_bound_hosts(), None)
        if bound:
            run = Path(bound[1]["run_dir"])
        else:
            run = path.parent.resolve()
            path = run / path.name
            if not run.is_dir():
                raise ScopeError("Missing run folder.")
        with _run_lock(run):
            target = state_update_path(path)
            if target.parent != run:
                raise ScopeError("State destination changed while waiting to write.")
            yield target


def deactivate(session_id: str, *, expected: bytes | None = None) -> None:
    path = binding_path(session_id)
    if not path.parent.is_dir():
        return
    with _change_lock():
        # Delayed Stop handlers may only release their original nonce and lease.
        # Compare the entire snapshot so recovery also works with damaged JSON.
        if expected is not None and binding_bytes(session_id) != expected:
            return
        _release(path)
        for marker in path.parent.glob(path.stem + ".*"):
            if re.fullmatch(r"[a-f0-9]{64}\.[a-f0-9]{32}\.(?:seen|checked)", marker.name):
                marker.unlink(missing_ok=True)
