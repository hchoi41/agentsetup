"""Control only this session's Query Trail checks (spec 1.5). No global config edits."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from lib import session_scope as scope  # noqa: E402

# The run skill has the same five handlers. Codex also names its native apply_patch tool.
POLICY = (
    ("PreToolUse", "Bash|PowerShell", "gate.py", 20),
    ("PreToolUse", "mcp__.*", "gate.py", 20),
    ("PreToolUse", "Write|Edit|MultiEdit|NotebookEdit|apply_patch", "edit_guard.py", 20),
    ("PostToolUse", "Bash|PowerShell", "csv_check.py", 30),
    ("Stop", "", "stop_check.py", 20),
)


def hook_command(handler: str) -> str:
    argv = [sys.executable, "-I", "-X", "utf8", "-B", str(ROOT / "hooks" / "dispatch.py"), handler]
    if os.name == "nt":
        # PowerShell, including spaces and literal dollar signs in installation paths.
        return "& " + " ".join("'" + x.replace("'", "''") + "'" for x in argv) + "; exit $LASTEXITCODE"
    return shlex.join(argv)


def codex_flags() -> list[str]:
    """Build additive, process-local Codex config flags. Leave hook review to Codex."""
    # Codex lists this process layer alongside existing hooks.json and config.toml
    # entries. Copying those entries into our flags would run them twice.
    groups: dict[str, list[str]] = {}
    for event, matcher, handler, timeout in POLICY:
        cmd = json.dumps(hook_command(handler), ensure_ascii=False)
        spec = f'{{type="command",command={cmd},timeout={timeout}}}'
        match = f'matcher={json.dumps(matcher)},' if matcher else ""
        groups.setdefault(event, []).append("{" + match + "hooks=[" + spec + "]}")
    flags = []
    for event, rows in groups.items():
        flags.extend(["-c", f"hooks.{event}=[{','.join(rows)}]"])
    return flags


def codex_cli() -> list[str]:
    path = shutil.which("codex")
    if not path:
        raise scope.ScopeError("Codex CLI is not on PATH.")
    if os.name == "nt" and Path(path).suffix.lower() in (".cmd", ".bat"):
        # Keep TOML out of cmd.exe when the npm install provides a batch shim.
        js = Path(path).parent / "node_modules/@openai/codex/bin/codex.js"
        node = shutil.which("node")
        if js.is_file() and node:
            return [node, str(js)]
        raise scope.ScopeError("Use the native Codex CLI or its npm distribution.")
    return [path]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    actions = ap.add_subparsers(dest="action", required=True)
    actions.add_parser("codex", help="open a dedicated Codex CLI session, then explicitly select the run skill")
    for name in ("activate", "check", "deactivate"):
        sub = actions.add_parser(name)
        sub.add_argument("--session-id", help="host session identifier (Codex defaults to CODEX_THREAD_ID)")
        if name != "deactivate":
            sub.add_argument("--run-dir", type=Path, required=True)
    args = ap.parse_args()
    try:
        scope.require_absolute_home()
        if args.action == "codex":
            if any(os.environ.get(name) for name in
                   ("CODEX_THREAD_ID", "CLAUDECODE", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID")):
                raise scope.ScopeError("Start this launcher from your own terminal, outside Codex and Claude Code.")
            print("In the new session review the Query Trail hooks and explicitly select the run skill.", flush=True)
            return subprocess.call([*codex_cli(), *codex_flags()])
        sid = args.session_id if args.session_id is not None else os.environ.get("CODEX_THREAD_ID", "")
        if args.action == "activate":
            scope.activate(sid, args.run_dir)
            print("Query Trail bound to this session. Run check as a separate tool call before preflight.")
        elif args.action == "check":
            scope.check(sid, args.run_dir)
            print("Query Trail confirmed a PreToolUse dispatch in this session.")
        else:
            scope.deactivate(sid)
            print("Query Trail detached from this session. Run files are unchanged.")
        return 0
    except (OSError, ValueError) as exc:
        print(f"query-trail: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
