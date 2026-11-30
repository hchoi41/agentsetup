"""Job config loading and validation (charter §2)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from . import presets
from .role_names import (DEFAULT_STAGE, MANDATORY, OPTIONAL, PAIR, PRIMARY, STAGES, is_builtin,
                         is_repeated_reviewer, primary_reviewers)
from .seats import can_check_sources, resolve_read_dirs

CLIS = ("claude", "codex", "copilot", "fake", "internal")
DEFAULT_ROUNDS = 10
MAX_ITERATIONS_PER_MILESTONE = 12


class ConfigError(ValueError):
    pass


class PresetConfigError(ConfigError):
    """A rejected preset needs a conductor decision before launch."""

    def __init__(self, message: str, job_name: str):
        super().__init__(message)
        self.job_name = job_name


@dataclass
class Role:
    name: str
    seat: str
    cli: str
    model: str = ""
    effort: str = ""
    stage: str | None = None
    receives: list = field(default_factory=list)
    hands_off_to: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class Job:
    name: str
    roles: dict
    spec_path: Path
    source_paths: list
    brief: str
    artifact_name: str
    milestones: list
    planned_functions: list
    max_iterations: int = DEFAULT_ROUNDS
    token_cap: int | None = None
    double_check: dict = field(default_factory=lambda: {"enabled": False})
    double_check_source: str = "default"
    project: str | None = None
    user_channel: bool = True
    raw: dict = field(default_factory=dict)
    path: Path | None = None
    preset: str | None = None
    preset_report: dict | None = None
    artifact: Path | None = None
    structured_output: bool = True
    max_run_rounds: int = DEFAULT_ROUNDS
    qa_fix: bool = False

    @property
    def intent(self) -> str:
        return self.raw.get("intent", self.brief)

    @property
    def can_check_sources(self) -> bool:
        return can_check_sources(self.roles)


def load_job(path: str | Path, *, config_source: str = "agent") -> Job:
    """Load a job. A job-config double_check is honoured only for config_source='user'."""
    path = Path(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    return validate_job(raw, path=path, config_source=config_source)


def _resolve_role_paths(entry: dict, base: Path) -> dict:
    entry = dict(entry)
    if "read_dirs" in entry:
        entry["read_dirs"] = resolve_read_dirs(entry["read_dirs"], base)
    if isinstance(entry.get("replacement"), dict):
        entry["replacement"] = _resolve_role_paths(entry["replacement"], base)
    return entry


def no_reviewer_reason(roles: dict) -> str:
    reason = "blocked: no reviewer assigned"
    if all(name in roles for name in PAIR):
        reason += (" (no accuracy_reviewer or cold_reviewer line; accuracy_reviewer_2 and "
                   "cold_reviewer_2 are the double-check pair and run only alongside them)")
    return reason


def _round_limit(raw, key, scope):
    value = raw.get(key, DEFAULT_ROUNDS)
    message = (f"{key} must be a whole number from 1 to {MAX_ITERATIONS_PER_MILESTONE} {scope} "
               f"({MAX_ITERATIONS_PER_MILESTONE} is the maximum tikitaka)")
    if isinstance(value, str):
        try:
            value = int(value)
        except ValueError:
            raise ConfigError(message) from None
    if type(value) is not int or not 1 <= value <= MAX_ITERATIONS_PER_MILESTONE:
        raise ConfigError(message)
    return value


def validate_job(raw: dict, *, path: Path | None = None, config_source: str = "agent") -> Job:
    base = path.parent if path else Path.cwd()
    job_name = raw.get("name") or (path.stem if path else "job")
    structured_output = raw.get("structured_output", True)
    if not isinstance(structured_output, bool):
        raise ConfigError("'structured_output' must be a boolean")
    qa_fix = raw.get("qa_fix", False)
    if not isinstance(qa_fix, bool):
        raise ConfigError("'qa_fix' must be a boolean")
    report = None
    if "preset" in raw:
        try:
            roles_raw, report = presets.resolve_preset(raw["preset"], raw)
        except presets.PresetError as e:
            raise PresetConfigError(str(e), job_name) from e
        roles_raw.setdefault("orchestrator", {"seat": "engine", "cli": "internal"})
        roles_raw.setdefault("auditor", {"seat": "engine-audit", "cli": "internal"})
    else:
        roles_raw = raw.get("roles") or {}
        missing = [r for r in MANDATORY if r not in roles_raw]
        if missing:
            if set(missing) == set(PRIMARY) and not primary_reviewers(roles_raw):
                raise ConfigError(no_reviewer_reason(roles_raw))
            raise ConfigError(f"missing mandatory role(s): {missing}")

    roles: dict[str, Role] = {}
    seats: dict[str, str] = {}
    for name, r in roles_raw.items():
        if not isinstance(r, dict) or not r.get("seat") or not r.get("cli"):
            raise ConfigError(f"role {name}: 'seat' and 'cli' are required")
        if r["cli"] not in CLIS:
            raise ConfigError(f"role {name}: unknown cli {r['cli']!r}")
        stage = "review" if is_repeated_reviewer(name) else r.get("stage", DEFAULT_STAGE.get(name))
        if not is_builtin(name) and stage not in STAGES:
            raise ConfigError(f"role {name}: new roles need a 'stage' from {STAGES}")
        known = {"seat", "cli", "model", "effort", "stage", "receives", "hands_off_to"}
        extra = _resolve_role_paths({k: v for k, v in r.items() if k not in known}, base)
        roles[name] = Role(name, r["seat"], r["cli"], r.get("model", ""), r.get("effort", ""), stage,
                           list(r.get("receives", [])), r.get("hands_off_to", ""), extra)
    for name, role in roles.items():
        if role.seat in seats:
            raise ConfigError(f"duplicate seat alias {role.seat!r} on roles {seats[role.seat]} and {name}")
        seats[role.seat] = name
    dc = raw.get("double_check") or {"enabled": False}
    dc_source = "default"
    if "double_check" in raw:
        if config_source != "user":
            dc = {"enabled": False, "ignored": True}
            dc_source = "ignored:agent-written job config"
        else:
            dur = (dc.get("duration") or {"type": "iterations", "n": 1})
            if dur.get("type") != "iterations":
                raise ConfigError("job-config double_check.duration.type accepts only 'iterations'")
            if int(dur.get("n", 0)) < 1:
                raise ConfigError("double_check.duration.n must be >= 1")
            dc_source = "user job config"
    undefined = [n for n in raw.get("require_logins", []) if n not in (raw.get("login_commands") or {})]
    if undefined:
        raise ConfigError(f"require_logins names without a command in login_commands: {undefined}")
    mi = _round_limit(raw, "max_iterations", "per milestone loop")
    mr = _round_limit(raw, "max_run_rounds", "across the run")
    tc = raw.get("token_cap")
    spec = raw.get("spec")
    if not spec:
        raise ConfigError("'spec' (path to the spec the artifact must satisfy) is required")
    if "intent" in raw and not isinstance(raw["intent"], str):
        raise ConfigError("'intent' must be text")
    artifact = raw.get("artifact")
    if artifact is not None and (not isinstance(artifact, str) or not artifact.strip()):
        raise ConfigError("'artifact' must be a non-empty path")
    return Job(
        name=job_name,
        roles=roles,
        spec_path=(base / spec).resolve(),
        source_paths=[(base / s).resolve() for s in raw.get("sources", [])],
        brief=raw.get("brief", ""),
        artifact_name=raw.get("artifact_name", "artifact.md"),
        milestones=list(raw.get("milestones", [])),
        planned_functions=list(raw.get("planned_functions", [])),
        max_iterations=mi,
        max_run_rounds=mr,
        token_cap=int(tc) if tc is not None else None,
        double_check=dc,
        double_check_source=dc_source,
        project=raw.get("project"),
        user_channel=bool(raw.get("user_channel", True)),
        raw=raw,
        path=path,
        preset=raw.get("preset"),
        preset_report=report,
        artifact=(base / artifact).resolve() if artifact is not None else None,
        structured_output=structured_output,
        qa_fix=qa_fix,
    )


def double_check_pair_present(job: Job) -> bool:
    return all(n in job.roles for n in PAIR)


def extension_roles(job: Job, stage: str) -> list:
    """Roles beyond the built-ins that are dispatched at stage (charter §2)."""
    return [r for n, r in job.roles.items() if not is_builtin(n) and r.stage == stage]
