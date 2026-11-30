"""Seat adapters. Every call is a fresh subprocess with a scrubbed environment, an empty working
directory, and the prompt on stdin (never argv). No timeout by default (cut-off prevention rule)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import gates, preflight, prompts
from .prompts import READ_TOOLS
from .role_names import PAIR, PRIMARY, is_repeated_reviewer
from .runlog import append_process_event

ALLOWED_TOOLS = frozenset(READ_TOOLS)
ULTRACODE_TOOLS = (*READ_TOOLS, "Agent", "Workflow")


@dataclass
class SeatResult:
    text: str
    tokens: int
    incomplete: bool = False
    cutoff_reason: str = ""
    returncode: int = 0
    stderr: str = ""
    usage: dict | None = None


def _sum_usage(u: dict) -> tuple:
    """(billable tokens excluding cache reads, cache-read tokens)."""
    if not isinstance(u, dict):
        return 0, 0
    nums = {k: int(v) for k, v in u.items() if k.endswith("tokens") and isinstance(v, (int, float))}
    cache_read = sum(v for k, v in nums.items() if "cache_read" in k or k == "cached_input_tokens")
    return sum(nums.values()) - cache_read, cache_read


def _codex_tokens(events_path: Path) -> int:
    total = 0
    try:
        for line in events_path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if isinstance(ev, dict):
                u = ev.get("usage") or (ev.get("msg") or {}).get("usage") or {}
                if isinstance(u, dict) and u:
                    total = max(total, _sum_usage(u)[0])
    except OSError:
        pass
    return total


def resolve_read_dirs(values, base: Path) -> list[str]:
    if not isinstance(values, list) or not all(isinstance(p, str) and p.strip() for p in values):
        raise preflight.PreflightError("read_dirs must be a list of non-empty folder paths")
    return [str((base / p).resolve()) for p in values]


def tool_names(role) -> list[str]:
    """Validate the route before resolving an executable or starting a subprocess."""
    ultra = role.extra.get("ultracode", False)
    if not isinstance(ultra, bool):
        raise preflight.PreflightError(f"{role.name}: ultracode must be a boolean")
    repeated = is_repeated_reviewer(role.name)
    reviewer = role.name in (*PRIMARY, *PAIR) or repeated
    allowed = ULTRACODE_TOOLS if ultra and reviewer else READ_TOOLS
    names = role.extra.get("tools", list(allowed) if ultra else [])
    if not isinstance(names, list):
        raise preflight.PreflightError(f"{role.name}: tools must be a list of tool names")
    for name in names:
        if not isinstance(name, str) or name not in allowed:
            raise preflight.PreflightError(f"{role.name}: tool {name!r} is outside the read-only tool list")
    if names or ultra:
        if role.name not in gates.ROLE_LETTER and not repeated and role.name != "source_checker":
            raise preflight.PreflightError(f"{role.name}: tool seats are for reviewers and source_checker only")
        if role.cli not in ("claude", "fake"):
            raise preflight.PreflightError(f"{role.name}: this tool route requires a Claude seat")
    elif role.extra.get("read_dirs"):
        raise preflight.PreflightError(f"{role.name}: read_dirs requires a tool seat")
    return names


def can_check_sources(roles: dict) -> bool:
    role = roles.get("source_checker")
    if role is None:
        return False
    if role.cli == "claude":
        return bool(tool_names(role))
    # Codex has its read-only sandbox. A fake checker supplies scripted observations.
    return role.cli in ("codex", "fake")


def missing_effort(cli, effort, options) -> bool:
    if cli not in ("claude", "codex") or (cli == "claude" and options.get("ultracode") is True):
        return False
    return not isinstance(effort, str) or not effort.strip()


def build_argv(role, out_md: Path, schema=None) -> list:
    names = tool_names(role)
    if missing_effort(role.cli, role.effort, role.extra):
        raise preflight.PreflightError(f"{role.name} has no effort (the preset or job input must supply it)")
    if role.cli == "codex":
        exe = preflight.resolve_application("codex")
        sandbox = preflight.codex_sandbox_args(role.name, role.extra.get("sandbox"))
        out_md = Path(out_md).resolve()
        flags = []
        if schema is not None:
            path = out_md.with_suffix(".schema.json")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(schema, ensure_ascii=False, indent=1), encoding="utf-8")
            flags = ["--output-schema", str(path)]
        return [exe, "exec", "--ignore-user-config", "--skip-git-repo-check",
                "-m", role.model, "-c", f"model_reasoning_effort={role.effort}",
                *sandbox, "--json", "-o", str(out_md), *flags, "-"]
    if role.cli == "claude":
        exe = preflight.resolve_application("claude")
        ultra = role.extra.get("ultracode", False)
        effort = [] if ultra else ["--effort", role.effort]
        tools = ["--tools", *(names or [""])]
        if names or ultra:
            tools.extend(["--allowedTools", *(names or [""])])

        dirs = resolve_read_dirs(role.extra.get("read_dirs", []), Path.cwd())
        argv = [exe, "-p", "--model", role.model, *effort,
                "--no-session-persistence", "--output-format", "json", *tools,
                "--strict-mcp-config", "--setting-sources", role.extra.get("setting_sources", "")]
        if dirs:
            argv.extend(["--add-dir", *dirs])
        if schema is not None:
            argv.extend(["--json-schema", json.dumps(schema, ensure_ascii=False, separators=(",", ":"))])
        return argv
    if role.cli == "fake":
        return [sys.executable, "-I", str(Path(role.extra["script"]).resolve())]
    raise ValueError(f"no adapter for cli {role.cli!r}")


def _object_from_stdout(stdout: str) -> dict | None:
    try:
        value = json.loads(stdout)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _tool_log(out_prefix, role, argv, envelope):
    model_usage = envelope.get("modelUsage")
    models = {}
    if isinstance(model_usage, dict):
        for name, usage in model_usage.items():
            models[name] = {"outputTokens": usage.get("outputTokens") if isinstance(usage, dict) else None}
    usage = envelope.get("usage")
    turns = envelope.get("num_turns")
    record = {
        "argv": argv,
        "num_turns": turns if type(turns) is int else None,
        "modelUsage": models,
        "usage": {"output_tokens": usage.get("output_tokens") if isinstance(usage, dict) else None},
    }
    origin = envelope.get("origin")
    if isinstance(origin, dict) and "kind" in origin:
        record["origin"] = {"kind": origin["kind"]}
    if "total_cost_usd" in envelope:
        record["total_cost_usd"] = envelope["total_cost_usd"]
    path = out_prefix.with_name(out_prefix.name + ".seatlog.json")
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")

    folder = out_prefix.parent
    directory = folder.parent if folder.name == "calls" else folder
    tag = out_prefix.name.removesuffix(f"_{role.seat}")
    count = record["num_turns"] if record["num_turns"] is not None else "unknown"
    line = f"tool seat {role.seat} {tag}: turns {count}, models {json.dumps(list(models), ensure_ascii=False)}"
    if record.get("origin", {}).get("kind") == "task-notification":
        line += ", final turn origin task-notification"
    if role.extra.get("ultracode"):
        line += ", ultracode unconfirmed"
    append_process_event(directory, line)


def run_seat(role, prompt: str, *, out_prefix: Path, env: dict, schema=None) -> SeatResult:
    """Run one seat once. A user-set cutoff marks the response incomplete."""
    names = tool_names(role)
    ultra = role.extra.get("ultracode", False)
    if ultra:
        prompt = prompts.ultracode_prompt(prompt, names)
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    out_md = out_prefix.with_suffix(".md")
    # The hand conductor wraps the two-argument form of build_argv.
    argv = build_argv(role, out_md) if schema is None else build_argv(role, out_md, schema=schema)
    preflight.check_argv(argv)
    env = dict(env)
    profile_env = {"claude": "CLAUDE_CONFIG_DIR", "codex": "CODEX_HOME"}.get(role.cli)
    if profile_env and role.extra.get("_profile_path"):
        env[profile_env] = role.extra["_profile_path"]
    if role.cli == "claude":
        env["CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"] = "0"
    cutoff = role.extra.get("cutoff_seconds")
    out_prefix.with_suffix(".prompt.md").write_text(prompt, encoding="utf-8")
    invocation = argv
    if role.cli == "fake" and schema is not None:
        invocation = {"argv": argv, "schema": schema.get("title", "custom")}
    out_prefix.with_suffix(".argv.json").write_text(json.dumps(invocation, ensure_ascii=False, indent=1), encoding="utf-8")

    envelope = None
    try:
        with tempfile.TemporaryDirectory(prefix="tikitaka_seat_") as cwd:
            try:
                p = subprocess.run(argv, input=prompt, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", cwd=cwd, env=env, timeout=cutoff)
            except subprocess.TimeoutExpired as e:
                partial = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
                envelope = _object_from_stdout(partial)
                return SeatResult(partial, 0, True, f"user-set cutoff_seconds={cutoff}", -1, "")
        stdout, stderr = p.stdout or "", p.stderr or ""
        out_prefix.with_suffix(".stdout.txt").write_text(stdout, encoding="utf-8")
        out_prefix.with_suffix(".err").write_text(stderr, encoding="utf-8")
        tokens, text, usage = 0, "", None
        if role.cli == "codex":
            events = out_prefix.with_suffix(".events.jsonl")
            events.write_text(stdout, encoding="utf-8")
            tokens = _codex_tokens(events)
            text = out_md.read_text(encoding="utf-8") if out_md.exists() else ""
        elif role.cli in ("claude", "fake"):
            envelope = _object_from_stdout(stdout)
            if envelope is None:
                text = stdout
            else:
                structured = envelope.get("structured_output")
                fallback = envelope.get("result", "")
                if isinstance(structured, dict):
                    text = json.dumps(structured, ensure_ascii=False)
                elif isinstance(fallback, str):
                    text = fallback
                usage = envelope.get("usage") or {}
                tokens = _sum_usage(usage)[0]
            out_md.write_text(text, encoding="utf-8")
        incomplete = "Background tasks still running" in stderr and "stopping them" in stderr
        return SeatResult(text, tokens, incomplete, "headless harness stopped background work" if incomplete else "",
                          p.returncode, stderr[-2000:], usage)
    finally:
        if names or ultra:
            _tool_log(out_prefix, role, argv, envelope or {})
