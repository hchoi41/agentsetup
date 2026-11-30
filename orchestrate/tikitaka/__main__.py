"""CLI for running jobs, recording hand-conducted decisions and managing profiles."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import access, follow_on, gates, preflight, profiles, selection
from .config import ConfigError, PresetConfigError, load_job
from .engine import Engine, Escalation
from .runlog import RunLog, append_records, decision_issue, record_decision


def _run_dir(args, job_name):
    if args.run_dir:
        return Path(args.run_dir)
    base = Path(args.hub) / "_orchestrate" / f"{job_name}_{time.strftime('%Y%m%d_%H%M%S')}"
    directory = base
    if args.follow_on:
        n = 1
        while directory.exists():
            n += 1
            directory = base.with_name(f"{base.name}_{n}")
    return directory


def _decision_cmd(args):
    try:
        record = gates.validate_decision(json.loads(args.record.read_text(encoding="utf-8-sig")))
        routed = gates.route_decision(record, can_check=args.can_check)
    except (ValueError, OSError) as e:
        print(f"invalid decision record: {e}")
        return 2
    with preflight.RunLock(args.run / "run"):
        entry = record_decision(args.run, record, routed)
        if routed["code_route"] == "issue_up":
            append_records(args.run / "issue_ups.json", [decision_issue(entry)])
    print(f"{routed['code_route']} (defect: {routed['defect'] or 'none'}): {routed['why']}")
    return {"proceed": 0, "issue_up": 3, "source_check": 4}[routed["code_route"]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tikitaka")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--config", required=True)
    r.add_argument("--config-from-user", action="store_true", help="the user wrote/passed this config (honours double_check)")
    r.add_argument("--project")
    r.add_argument("--session")
    r.add_argument("--override", action="append", default=[], help="role=ENV1,ENV2 (user-typed)")
    r.add_argument("--hub", default=str(selection.INSTALLATION_ROOT))
    r.add_argument("--run-dir")
    r.add_argument("--follow-on", type=Path, help="read the last artifact and work list from this earlier run")
    r.add_argument("--preflight-only", action="store_true", help="run setup checks and write the run record without calling any seat")
    d = sub.add_parser("decision")
    d.add_argument("--run", required=True, type=Path)
    d.add_argument("--record", required=True, type=Path)
    d.add_argument("--can-check", action="store_true")
    pr = sub.add_parser("profiles")
    pr.add_argument("action", nargs="?", choices=["list", "create", "login"], default="list")
    pr.add_argument("--cli", choices=sorted(profiles.CLIS))
    pr.add_argument("--name")
    pr.add_argument("--no-status", action="store_true", help="list without running each CLI's login status check")
    c = sub.add_parser("clear-project-overrides")
    c.add_argument("slug")
    a = ap.parse_args(argv)
    if a.cmd == "decision":
        return _decision_cmd(a)
    if a.cmd == "clear-project-overrides":
        access.clear_project_overrides(a.slug)
        print(f"cleared overrides for project {a.slug}")
        return 0
    if a.cmd == "profiles":
        return _profiles_cmd(a)
    try:
        job = load_job(a.config, config_source="user" if a.config_from_user else "agent")
    except PresetConfigError as e:
        run_dir = _run_dir(a, e.job_name)
        reason = f"blocked: invalid preset: {e}"
        if a.follow_on:
            try:
                follow_on.check_destination(run_dir, a.follow_on)
            except follow_on.FollowOnError as unsafe:
                print(f"escalated: {unsafe}")
                return 3
        with preflight.RunLock(run_dir / "run"):
            RunLog(run_dir).issue_up(reason, "have the user correct the preset selection, assignment or table", None, 0)
        print(f"{reason}\nescalated: {run_dir}")
        return 3
    except ConfigError as e:
        print(f"invalid job: {e}", file=sys.stderr)
        return 1
    if a.project:
        job.project = a.project
    run_dir = _run_dir(a, job.name)
    overrides = []
    for o in a.override:
        role, _, envs = o.partition("=")
        overrides.append({"roles": [role], "access": [e for e in envs.split(",") if e]})
    if a.follow_on:
        try:
            follow_on.check_destination(run_dir, a.follow_on)
        except follow_on.FollowOnError as e:
            print(f"escalated: {e}")
            return 3
    try:
        with preflight.RunLock(run_dir / "run"):
            engine = Engine(job, run_dir, hub=Path(a.hub), session_id=a.session, cli_overrides=overrides,
                            follow_on=a.follow_on, profile_check=_check_profiles)
            status = engine.run(preflight_only=a.preflight_only)
    except Escalation as e:
        print(f"escalated: {e.reason}")
        return 3
    if engine.preflight_error:
        print(engine.preflight_error)
    print(f"{status}: {run_dir}")
    return {"finished": 0, "preflight_ok": 0, "escalated": 3,
            "preflight_failed": engine.preflight_exit_code}.get(status, 1)


def _ask(question: str, input_fn=input) -> bool:
    try:
        return input_fn(question + " [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def _check_profiles(job, *, interactive=None, input_fn=input, create=profiles.create, login=profiles.login):
    """Stop before any model is called when a seat's profile is missing or logged out."""
    if not any(r.cli in profiles.CLIS for r in job.roles.values()):
        return None
    interactive = sys.stdin.isatty() if interactive is None else interactive
    for _ in range(3):
        try:
            profiles.resolve_job_profiles(job)
            return None
        except profiles.ProfileError as e:
            print(str(e))
            if not e.fixes:
                print("Fix the job config's \"profile\" values (see `python -m tikitaka profiles`), or create one with\n"
                      "  python -m tikitaka profiles create --cli <claude|codex> --name <cli>-<name>")
                return 3
            if not interactive:
                print("The user must decide. To fix, run:")
                for action, cli, name in e.fixes:
                    print(f"  python -m tikitaka profiles {action} --cli {cli} --name {name}")
                return 3
            q = "No agent profiles found. Create agent profiles now?" if e.none_found else "Fix these profiles now?"
            if not _ask(q + " (" + "; ".join(f"{a} {c} profile {n}" for a, c, n in e.fixes) + ")", input_fn):
                print("Stopped: no profile changes made.")
                return 3
            for action, cli, name in e.fixes:
                if action == "create":
                    create(cli, name)
                else:
                    login(cli, profiles.profile_dir(cli, name))
    return 3


def _profiles_cmd(a) -> int:
    if a.action in ("create", "login"):
        if not (a.cli and a.name):
            print(f"profiles {a.action} needs --cli and --name")
            return 2
        if a.action == "login":
            rc = profiles.login(a.cli, profiles.profile_dir(a.cli, a.name))
            print(f"{a.cli} login for profile {a.name} exited {rc}")
            return 0 if rc == 0 else 1
        p = profiles.create(a.cli, a.name)
        print(f"created {p.cli} profile {p.name}: {p.path}")
        return 0
    found = profiles.discover()
    if not any(found.values()):
        print("No agent profiles found on this machine.")
        if sys.stdin.isatty() and _ask("Create agent profiles now?"):
            for cli in profiles.CLIS:
                if _ask(f"Create a {cli} profile?"):
                    name = input(f"name ({cli} or {cli}-<name>): ").strip() or cli
                    p = profiles.create(cli, name)
                    print(f"created {p.cli} profile {p.name}: {p.path}")
        return 0
    for cli, ps in found.items():
        for p in ps:
            status = "" if a.no_status else "  " + profiles.login_status(p)[1]
            print(f"{cli:7} {p.name:24} {p.path}{status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
