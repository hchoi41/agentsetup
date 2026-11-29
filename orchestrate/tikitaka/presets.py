"""Read the user's local role presets and assignment tables."""
from __future__ import annotations

import os
import re
from collections import Counter
from pathlib import Path

from . import access, profiles
from .role_names import DEFAULT_STAGE, PRIMARY, STAGES, is_builtin

_NAMES = tuple(f"preset-{i}" for i in range(1, 6))
_MODEL = re.compile(r"[a-z0-9][a-z0-9._:-]*")
_EFFORT = re.compile(r"[a-z]+")
_TABLE_CLIS = ("claude", "codex", "fake")


class PresetError(ValueError):
    pass


def presets_dir() -> Path:
    override = os.environ.get("TIKITAKA_PRESETS_DIR")
    return Path(override) if override else access.settings_root() / "presets"


def list_presets() -> tuple[list[str], list[str]]:
    """Return present recognised stems and ignored .txt filenames, both sorted."""
    folder = presets_dir()
    try:
        names = sorted(p.name for p in folder.iterdir() if p.suffix.lower() == ".txt" and p.is_file())
    except FileNotFoundError:
        return [], []
    except OSError as e:
        raise PresetError(f"{folder}: {e}") from e
    recognised = [n for n in _NAMES if f"{n}.txt" in names]
    allowed = {f"{n}.txt" for n in recognised}
    return recognised, [n for n in names if n not in allowed]


def _lines(path: Path, *, optional=False):
    try:
        with path.open(encoding="utf-8-sig") as stream:
            for number, line in enumerate(stream, 1):
                original = line.rstrip("\r\n")
                data = original.partition("#")[0].strip()
                if data:
                    yield number, original, [part.strip() for part in data.split("|")]
    except FileNotFoundError as e:
        if not optional:
            raise PresetError(f"{path}: file is absent") from e
    except (OSError, UnicodeError) as e:
        raise PresetError(f"{path}: {e}") from e


def _error(path, number, original, reason):
    return PresetError(f"{path} line {number}: {reason}\n{original}")


def _table(root: Path, filename: str) -> dict:
    path = root / filename
    entries = {}
    for number, original, fields in _lines(path, optional=True):
        if len(fields) != 3 or not all(fields):
            raise _error(path, number, original, "expected three non-empty fields")
        name, cli, value = fields
        if cli not in _TABLE_CLIS:
            raise _error(path, number, original, f"unknown cli {cli!r}")
        if filename == "models.txt":
            key, target = (name.casefold(), cli), value
        else:
            key = name
            target = (cli, str((root / value).resolve()) if cli == "fake" else value)
        if key in entries and entries[key] != target:
            raise _error(path, number, original, f"conflicting assignments for {name!r}")
        entries[key] = target
    return entries


def _assignment(agent, model, effort, direct, agents, models):
    target = direct.get(agent) or agents.get(agent)
    if target is None:
        raise ValueError(f"unknown agent {agent!r}")
    cli, profile = target
    if cli != "fake":
        mapped = models.get((model.casefold(), cli))
        if mapped is not None:
            model = mapped
        elif not _MODEL.fullmatch(model):
            raise ValueError(f"unresolvable model {model!r} for {cli}")

    effort = effort.lower()
    if effort in ("extra high", "x-high"):
        effort = "xhigh"
    result = {"cli": cli, "model": model, "profile" if cli != "fake" else "script": profile}
    if effort == "ultracode":
        if cli != "claude":
            raise ValueError("ultracode requires a claude seat")
        result.update(effort="", ultracode=True)
    elif _EFFORT.fullmatch(effort):
        result["effort"] = effort
    else:
        raise ValueError(f"malformed effort {effort!r}")
    return result


def _seat_alias(agent, role, used):
    base = re.sub(r"[^A-Za-z0-9_-]", "-", f"{agent}-{role}")
    seat = base
    suffix = 1
    while seat.casefold() in used:
        suffix += 1
        seat = f"{base}-{suffix}"
    used.add(seat.casefold())
    return seat


def resolve_preset(name, job_raw) -> tuple[dict, dict]:
    if name not in _NAMES:
        raise PresetError(f"{presets_dir()}: unknown preset {name!r}; expected preset-1 through preset-5")
    path = presets_dir() / f"{name}.txt"
    present, ignored = list_presets()
    if name not in present:
        raise PresetError(f"{path}: file is absent")

    root = access.settings_root()
    models = _table(root, "models.txt")
    agents = _table(root, "agents.txt")
    direct = {
        p.name: (cli, p.name)
        for cli, found in profiles.discover().items()
        for p in found
        if p.name == cli or p.name.startswith(f"{cli}-")
    }
    configured = job_raw.get("roles", {})
    if not isinstance(configured, dict):
        raise PresetError(f"{path}: the job config's roles block must be an object")

    roles, rows = {}, {}
    skipped = []
    counts = Counter()
    used = set()
    for number, original, fields in _lines(path):
        try:
            if len(fields) != 4:
                raise ValueError("expected four fields: role | agent | model | effort")
            base, agent, model, effort = fields
            if not base:
                raise ValueError("empty role name")
            counts[base] += 1
            ordinal = counts[base]
            if ordinal > 1 and is_builtin(base) and base not in PRIMARY:
                raise ValueError(f"repeated role {base!r}")
            role = base if ordinal == 1 else f"{base}_n{ordinal}"
            if role in rows:
                raise ValueError(f"duplicate role slot {role!r}")
            metadata = configured.get(role, {})
            if not isinstance(metadata, dict):
                raise ValueError(f"invalid job config entry for {role!r}")
            if not is_builtin(base):
                declaration = configured.get(base)
                if not isinstance(declaration, dict) or declaration.get("stage") not in STAGES:
                    raise ValueError(f"extension role {base!r} needs a job-config stage from {STAGES}")
                metadata = {**declaration, **metadata}
                if metadata.get("stage") not in STAGES:
                    raise ValueError(f"invalid job-config stage for {role!r}")

            source = {"line": number, "source": f"{name} line {number}"}
            if not any((agent, model, effort)):
                rows[role] = {**source, "skipped": True}
                skipped.append(role)
                continue
            if not all((agent, model, effort)):
                raise ValueError("partly filled line: agent, model and effort must all be filled")
            resolved = _assignment(agent, model, effort, direct, agents, models)
            resolved["seat"] = _seat_alias(agent, role, used)
            assignment_keys = {"seat", "cli", "model", "effort", "profile", "script", "_profile_path", "ultracode"}
            roles[role] = {**{k: v for k, v in metadata.items() if k not in assignment_keys}, **resolved}
            rows[role] = {**resolved, **source}
        except ValueError as e:
            raise _error(path, number, original, str(e)) from e

    # A staged extension can happen to generate the reserved fallback alias.
    if "auditor" not in roles:
        for role, entry in roles.items():
            if entry["seat"].casefold() == "engine-audit":
                seat = _seat_alias("engine", "audit", used)
                entry["seat"] = rows[role]["seat"] = seat
    known = dict.fromkeys((*DEFAULT_STAGE, *configured, *rows))
    return roles, {"preset": name, "roles": rows, "empty": [n for n in known if n not in roles],
                   "skipped": skipped, "ignored_files": ignored}
