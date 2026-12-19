"""Offline activation checks. Run python -B tests/install/test_query_trail_activation.py.

Payloads are JSON sent to the hooks. No vendor CLI, warehouse or agent is called.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "query-trail"
SESSION = PLUGIN / "scripts" / "session.py"
DISPATCH = PLUGIN / "hooks" / "dispatch.py"
EVENT = {"gate": "PreToolUse", "edit_guard": "PreToolUse", "csv_check": "PostToolUse", "stop_check": "Stop"}
PY = [sys.executable, "-I", "-X", "utf8", "-B"]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def store_json(path, **fields):
    path.write_text(json.dumps(fields), encoding="utf-8")


class ActivationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="qt hooks ")
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.env = dict(os.environ, QT_HOME=str(self.home), CODEX_THREAD_ID="host-A")
        self.a = self.run_folder("A")
        self.b = self.run_folder("B")
        self.legacy = self.home / "active_run.json"
        store_json(self.legacy, run_dir=str(self.b))
        self.before = self.legacy.read_bytes()

    def tearDown(self):
        self.assertEqual(self.before, self.legacy.read_bytes())

    def run_folder(self, name):
        path = self.home / "runs" / name
        path.mkdir(parents=True)
        store_json(path / "run_state.json", run_id=name, phase="P0", phase_status="pending",
                   level=60, attempt=1, updated_utc="2026-01-01T00:00:00Z", schema_version="1")
        return path

    def execute(self, args, payload=None, expected=0):
        proc = subprocess.run([*PY, *args], env=self.env, cwd=self.home, capture_output=True, timeout=20,
                              input=json.dumps(payload).encode("utf-8") if payload is not None else b"")
        self.assertEqual(proc.returncode, expected, (args, proc.stderr, proc.stdout))
        if expected == 0:
            self.assertFalse(proc.stderr, proc.stderr)
        return proc.stdout.decode("utf-8").strip()

    def session(self, action, path=None, sid=None, expected=0):
        args = [SESSION, action]
        if path:
            args.extend(["--run-dir", path])
        if sid is not None:
            args.extend(["--session-id", sid])
        return self.execute(args, expected=expected)

    def hook(self, handler, tool="", sid="host-A", expected=0, cwd=None, **inputs):
        payload = dict(session_id=sid, tool_name=tool, hook_event_name=EVENT[handler],
                       cwd=str(cwd or self.home), tool_input=inputs)
        return self.execute([DISPATCH, handler + ".py"], payload, expected)

    def test_no_install_handlers_or_implicit_skill(self):
        self.assertEqual(read(PLUGIN / "hooks/hooks.json")["hooks"], {})
        skills = list((PLUGIN / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(skills), 14)
        for skill in skills:
            fm = skill.read_text(encoding="utf-8").split("---\n")[1]
            self.assertIn("disable-model-invocation: true", fm)
            self.assertEqual("\nhooks:\n" in fm, skill.parent.name == "run")
            self.assertEqual((skill.parent / "agents/openai.yaml").read_text(encoding="utf-8").strip(),
                             "policy:\n  allow_implicit_invocation: false")
            if skill.parent.name == "run":
                self.assertEqual(fm.count("/hooks/dispatch.py"), 5)
                self.assertEqual(fm.count(" scoped\n"), 5)

    def test_catalogs_expose_supported_plugins(self):
        claude = {p["name"] for p in read(REPO / ".claude-plugin/marketplace.json")["plugins"]}
        codex = {p["name"] for p in read(REPO / ".agents/plugins/marketplace.json")["plugins"]}
        self.assertIn("query-trail", codex)
        self.assertEqual(claude - {"tasknames"}, codex)
        self.assertEqual(claude, {p.name for p in (REPO / "plugins").iterdir() if p.is_dir()})

    def test_idle_even_with_legacy_pointer_and_protected_files(self):
        store_json(self.b / "gate_request.json", gate="G0a")
        (self.b / "bad.csv").write_bytes(b"x\r\n")
        for handler, tool, inputs in [
            ("gate", "Bash", {"command": "codex exec example"}),
            ("gate", "PowerShell", {"command": "bq query 'SELECT 1'"}),
            ("gate", "mcp__bigquery__execute_sql", {}),
            ("edit_guard", "Write", {"file_path": str(self.b / "run_state.json")}),
            ("csv_check", "Bash", {}), ("stop_check", "", {}),
        ]:
            with self.subTest(handler=handler, tool=tool):
                self.assertEqual("", self.hook(handler, tool, **inputs))
        self.assertFalse((self.home / "sessions").exists())

    def test_activation_requires_new_pretooluse_receipt_each_time(self):
        self.session("check", self.a, expected=2)
        for _ in range(2):
            self.session("activate", self.a)
            self.session("check", self.a, expected=2)
            self.hook("gate", "Bash", sid="host-B", command="git status")
            self.session("check", self.a, expected=2)
            self.hook("gate", "Bash", command="git status")
            self.hook("gate", "mcp__local__read")
            self.hook("gate", "PowerShell", expected=2, command="bq query 'SELECT 1'")
            self.session("check", self.a, expected=2)
            self.hook("gate", "Bash", command=f'python "{SESSION}" check --run-dir "{self.a}"')
            self.session("check", self.a)
            self.session("check", self.b, expected=2)
        self.session("activate", self.b, expected=2)

    def test_warehouse_and_vendor_guards_are_local(self):
        self.session("activate", self.a)
        for tool, inputs in [
            ("Bash", {"command": "bq query 'SELECT 1'"}),
            ("PowerShell", {"command": "codex exec example"}),
            ("mcp__bigquery__execute_sql", {}),
            ("mcp__bigquery__list_tables", {}),
        ]:
            with self.subTest(tool=tool):
                self.hook("gate", tool, expected=2, **inputs)
                for sid in ("host-B", None, "", "../../invalid"):
                    self.hook("gate", tool, sid=sid, **inputs)
        self.hook("gate", "Bash", command="git status")
        self.hook("gate", "mcp__local__read")
        self.session("deactivate")
        self.hook("gate", "Bash", command="bq query 'SELECT 1'")
        self.session("deactivate")
        self.assertFalse(list((self.home / "sessions").iterdir()))

    def test_parallel_sessions_and_patch_moves(self):
        self.session("activate", self.a)
        self.session("activate", self.b, "host-B")
        for sid, here, other in (("host-A", self.a, self.b), ("host-B", self.b, self.a)):
            self.hook("edit_guard", "Write", sid, file_path=str(here / "notes.md"))
            self.hook("edit_guard", "Edit", sid, 2, file_path=str(other / "notes.md"))
            self.hook("edit_guard", "NotebookEdit", sid, 2, notebook_path=str(here / "run_state.json"))
            patch = "*** Begin Patch\n*** Add File: new.txt\n+hello\n"
            self.hook("edit_guard", "apply_patch", sid, cwd=here, command=patch + "*** End Patch")
            for line in ("*** Delete File: run_state.json", "*** Update File: ../outside.md",
                         "*** Update File: old.md\n*** Move to: ../outside.md"):
                self.hook("edit_guard", "apply_patch", sid, 2, cwd=here, command=patch + line + "\n*** End Patch")
        self.session("deactivate")
        self.hook("gate", "Bash", command="bq query 'SELECT 1'")
        self.hook("gate", "Bash", "host-B", 2, command="bq query 'SELECT 1'")

    def test_csv_checks_and_stop_release(self):
        self.session("activate", self.a)
        (self.a / "bad.csv").write_bytes(b"x\r\n")
        self.assertIn("bad.csv", self.hook("csv_check", "Bash"))
        self.assertFalse(self.hook("csv_check", "Bash", "host-B"))
        req = self.a / "gate_request.json"
        store_json(req, gate="G0a")
        self.assertEqual(json.loads(self.hook("stop_check"))["decision"], "block")
        self.hook("gate", "Bash", expected=2, command="bq query 'SELECT 1'")
        self.assertFalse(self.hook("stop_check", sid="host-B"))
        req.unlink()
        self.assertFalse(self.hook("stop_check"))
        self.hook("gate", "Bash", command="bq query 'SELECT 1'")
        self.session("check", self.a, expected=2)

    def test_pause_keeps_run_and_open_gate(self):
        self.session("activate", self.a)
        req = self.a / "gate_request.json"
        store_json(req, gate="G1")
        saved = (self.a / "run_state.json").read_bytes()
        self.session("deactivate")
        self.assertFalse(self.hook("stop_check"))
        self.assertEqual(read(req), {"gate": "G1"})
        self.assertEqual((self.a / "run_state.json").read_bytes(), saved)
        self.session("activate", self.a)
        self.assertIn("G1", self.hook("stop_check"))

    def test_one_owner_even_when_activations_race(self):
        # Independent processes contend for the same canonical run directory.
        import concurrent.futures

        def bind(i):
            sid = f"session-{i}"
            path = self.a if i % 2 else self.b / ".." / "A"
            return subprocess.run([*PY, SESSION, "activate", "--run-dir", path, "--session-id", sid],
                                  cwd=self.home, env=self.env, capture_output=True, timeout=20)

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(bind, range(4)))
        codes = [p.returncode for p in results]
        self.assertEqual(sorted(codes), [0, 2, 2, 2], [p.stderr for p in results])
        winner = f"session-{codes.index(0)}"
        for proc in results:
            if proc.returncode:
                self.assertIn(b"owns this run", proc.stderr)
        self.session("activate", self.b, "other")
        self.session("deactivate", sid="loser")
        self.session("activate", self.a, "third", 2)
        self.hook("stop_check", sid=winner)
        self.session("activate", self.a, "third")
        self.session("deactivate", sid="third")
        self.session("deactivate", sid="other")
        self.assertFalse(list((self.home / "sessions").iterdir()))
        locks = {run.with_name(f".{run.name}.query-trail-lock") for run in (self.a, self.b)}
        self.assertEqual(set(self.a.parent.iterdir()), {self.a, self.b} | locks)
        self.assertTrue(all(p.read_bytes() == b"" for p in locks))

    def test_two_homes_coordinate_local_commits_on_the_same_run(self):
        # Check the actual OS lock from another process, without a timed race.
        alias = self.run_alias("shared run", self.a)
        probe = """
import os, subprocess, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from lib import session_scope as scope
run, alias, other = map(Path, sys.argv[2:])
lock = run.with_name(".A.query-trail-lock")
child = '''
import errno, sys
with open(sys.argv[1], "a+b") as handle:
    handle.seek(0)
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
            sys.exit(3)
        raise
'''
def expect_lock(held):
    assert lock.is_file(), lock
    proc = subprocess.run([sys.executable, "-I", "-B", "-c", child, lock],
                          env=dict(os.environ, QT_HOME=str(other)), timeout=10)
    assert proc.returncode == (3 if held else 0), (held, proc.returncode)
with scope.state_update(alias / "run_state.json") as target:
    assert target == run / "run_state.json"
    expect_lock(True)
expect_lock(False)
with scope.local_update(scope.command_selection(alias)):
    expect_lock(True)
activate, release = scope._activate, scope._drop_owner
def check_activate(sid, path):
    expect_lock(True)
    return activate(sid, path)
def check_release(binding, path, lease):
    expect_lock(True)
    return release(binding, path, lease)
scope._activate, scope._drop_owner = check_activate, check_release
os.environ["QT_HOME"] = str(other)
scope.activate("host-B", run)
scope.deactivate("host-B")
expect_lock(False)
"""
        self.execute(["-c", probe, SESSION.parent, self.a.resolve(), alias, self.home / "second home"])

    def test_distinct_homes_share_run_ownership(self):
        self.session("activate", self.a)
        original = self.env["QT_HOME"]
        self.env["QT_HOME"] = str(self.home / "another-home")
        self.session("activate", self.a, "host-B", 2)
        self.session("deactivate", sid="host-B")
        self.env["QT_HOME"] = original
        self.hook("gate", "Bash", expected=2, command="bq query 'SELECT 1'")
        self.session("deactivate")

    def test_detach_corrupt_utf8_releases_only_its_own_run(self):
        self.session("activate", self.a)
        self.hook("gate", "Bash", command=f'python "{SESSION}" check --run-dir "{self.a}"')
        self.session("check", self.a)
        sessions = self.home / "sessions"
        binding, = sessions.glob("*.json")
        self.session("activate", self.b, "host-B")
        binding.write_bytes(b"\xfe\xff")
        self.hook("gate", "Bash", expected=2, command="git status")
        self.session("deactivate")
        self.assertFalse(binding.exists())
        self.session("activate", self.a, "host-C")
        self.session("activate", self.b, "host-D", 2)
        for sid in ("host-B", "host-C"):
            self.session("deactivate", sid=sid)
        self.assertFalse(list(sessions.iterdir()))

    def test_unpublished_reservation_refuses_only_its_owner_until_recovered(self):
        # Simulate interruption after _acquire and before JSON publication.
        reserve = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from lib import session_scope as scope
with scope._change_lock():
    path = scope.binding_path("host-A")
    path.parent.mkdir(parents=True, exist_ok=True)
    scope._acquire(path, Path(sys.argv[2]).resolve())
"""
        self.execute(["-c", reserve, SESSION.parent, self.a])
        folder = self.home / "sessions"
        claim, = folder.glob("*.claim")
        marker = self.a.with_name(".A.query-trail-owner")
        saved = (claim.read_bytes(), marker.read_bytes())
        self.assertFalse(claim.with_suffix(".json").exists())
        for shell in ("Bash", "PowerShell"):
            with self.subTest(shell=shell):
                self.hook("gate", shell, command="git status", expected=2)
                self.hook("gate", shell, command="bq query 'SELECT 1'", expected=2)
                self.hook("gate", shell, sid="host-B", command="git status")
        self.hook("edit_guard", "Edit", file_path=str(self.a / "notes.md"), expected=2)
        self.session("activate", self.a, sid="host-B", expected=2)
        self.session("check", self.a, expected=2)
        self.assertEqual(saved, (claim.read_bytes(), marker.read_bytes()))
        self.session("deactivate", sid="host-A")
        self.assertFalse(claim.exists())
        self.assertFalse(marker.exists())
        self.hook("gate", "Bash", command="git status")
        self.session("activate", self.a, sid="host-B")
        self.session("deactivate", sid="host-B")

    def test_written_state_instructions_work_without_an_exported_run(self):
        self.env.pop("RUN", None)
        self.session("activate", self.a)
        state = SESSION.parent / "lib" / "state.py"
        path = self.a / "run_state.json"
        for key in ("run", "rename", "report"):
            doc = (PLUGIN / "skills" / key / "SKILL.md").read_text(encoding="utf-8")
            self.assertNotIn('--state "$RUN/run_state.json" set', doc)
            self.assertIn('--state "<absolute path to run_state.json>" set', doc)
        for shell in ("Bash", "PowerShell"):
            with self.subTest(shell=shell):
                for flag, value in (("--status", "in_progress"), ("--blocked", "preflight.py exit 2: incomplete")):
                    command = f'python "{state}" --state "{path}" set {flag} "{value}"'
                    self.hook("gate", shell, command=command)
                    self.execute([state, "--state", path, "set", flag, value])
                self.assertEqual(read(path)["blocked_reason"], "preflight.py exit 2: incomplete")
                self.hook("gate", shell, command=f'python "{state}" --state "$RUN/run_state.json" '
                          'set --status in_progress', expected=2)
        self.session("deactivate")

    def test_lost_ownership_neither_passes_nor_removes_other_claim(self):
        self.session("activate", self.a)
        marker, = self.a.parent.glob(".*.query-trail-owner")
        marker.write_text("0" * 32, encoding="ascii")
        self.hook("gate", "Bash", expected=2, command="git status")
        self.session("check", self.a, expected=2)
        self.session("deactivate")
        self.assertEqual(marker.read_text(encoding="ascii"), "0" * 32)
        self.session("activate", self.a, "host-B", 2)

    def test_detach_with_damaged_recovery_record(self):
        self.session("activate", self.a)
        claim, = (self.home / "sessions").glob("*.claim")
        claim.write_bytes(b"\xfe\xff")
        self.session("deactivate")
        self.session("activate", self.a, "host-B")
        self.session("deactivate", sid="host-B")
        self.assertFalse(list((self.home / "sessions").iterdir()))

    def test_valid_but_wrong_lease_in_either_record(self):
        for extension in ("*.json", "*.claim"):
            with self.subTest(extension=extension):
                self.session("activate", self.a)
                item, = (self.home / "sessions").glob(extension)
                record = read(item)
                token = record["lease"]
                record["lease"] = ("1" if token[0] == "0" else "0") + token[1:]
                store_json(item, **record)
                self.session("deactivate")
                self.session("activate", self.a, "host-B")
                self.session("deactivate", sid="host-B")

    def test_repeated_stop_and_manual_detach_preserve_the_next_owner(self):
        import concurrent.futures

        self.session("activate", self.a)
        def stop(_):
            self.session("deactivate")
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            results = [pool.submit(stop, i) for i in range(4)]
            results[0].result()
            self.session("activate", self.a, "host-B")
            for result in results:
                result.result()
        self.hook("gate", "Bash", "host-B", 2, command="bq query 'SELECT 1'")
        self.session("deactivate", sid="host-B")

    def test_p10_resume_after_answer_reopens_work_before_phase_check(self):
        # The session checks themselves are stdlib-only. The phase script loads DuckDB.
        probe = subprocess.run([*PY, "-c", "from importlib.util import find_spec; "
                               "raise SystemExit(find_spec('duckdb') is None)"], env=self.env, timeout=10)
        if probe.returncode:
            self.skipTest("P10 integration needs the Query Trail DuckDB environment")
        state = PLUGIN / "scripts/lib/state.py"
        path = self.a / "run_state.json"
        store_json(path, **dict(read(path), phase="P10", phase_status="in_progress"))
        self.session("activate", self.a)
        self.execute([state, "--state", path, "set", "--status", "waiting_gate"])
        self.session("deactivate")
        self.session("activate", self.a)
        self.hook("gate", "Bash", command=f'python "{SESSION}" check --run-dir "{self.a}"')
        self.session("check", self.a)
        self.execute([state, "--state", path, "check", "--phase", "P10"], expected=2)
        self.execute([state, "--state", path, "set", "--status", "in_progress"])
        self.execute([state, "--state", path, "check", "--phase", "P10"])
        self.session("deactivate")

    def test_patch_command_and_rename_stay_inside_the_run(self):
        import re
        src = (PLUGIN / "scripts/session.py").read_text(encoding="utf-8")
        match = re.search(r'\("PreToolUse", "([^"]+)", "edit_guard\.py",', src)
        self.assertIsNotNone(match)
        self.assertRegex("apply_patch", match.group(1))
        run = (PLUGIN / "skills/run/SKILL.md").read_text(encoding="utf-8")
        # Claude matches its four edit tools. Codex additionally exposes apply_patch.
        self.assertIn("matcher: " + match.group(1).removesuffix("|apply_patch") + "\n", run)
        self.assertIn("skills/rename/SKILL.md", run)
        self.assertNotIn("/query-trail:rename", run)
        rename = (PLUGIN / "skills/rename/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("session.py check", rename)
        self.assertIn("G5", rename)
        self.assertIn("P10", rename)

    def test_bad_identifiers_missing_runs_and_damaged_state(self):
        for sid in ("", "../../other", "x" * 181, "host A"):
            self.session("activate", self.a, sid, 2)
        self.session("activate", self.home / "missing", expected=2)
        self.session("activate", self.a)
        (self.a / "run_state.json").write_text("{", encoding="utf-8")
        self.hook("gate", "Bash", expected=2, command="bq query 'SELECT 1'")
        self.hook("gate", "Bash", sid="host-B", command="git status")
        self.session("deactivate")
        self.hook("gate", "Bash", command="git status")

    def test_refuse_old_version_or_relative_home_before_binding(self):
        store_json(self.a / "run_config.json", plugin_version="0.1.1")
        self.session("activate", self.a, expected=2)
        self.env["QT_HOME"] = "relative"
        self.session("activate", self.b, expected=2)
        self.assertFalse((self.home / "sessions").exists())
        self.assertFalse((self.home / "relative").exists())

    def test_stop_uses_one_gate_decision_for_reply_and_ownership(self):
        # Complete the pending decision precisely after the first policy read.
        # The host response and the surviving owner must agree, even in this gap.
        driver = """
import sys
sys.path.insert(0, sys.argv[1])
import dispatch, stop_check
original = stop_check.reason
def complete_gate(run):
    why = original(run)
    if why:
        (run / 'gate_request.json').unlink()
    return why
stop_check.reason = complete_gate
dispatch.main('stop_check.py')
"""
        self.session("activate", self.a)
        store_json(self.a / "gate_request.json", gate="G1")
        event = dict(session_id="host-A", hook_event_name="Stop")
        result = self.execute(["-c", driver, DISPATCH.parent], event)
        self.assertTrue(result, "the pending gate was silently allowed after a second policy read")
        self.assertEqual(json.loads(result)["decision"], "block")
        self.assertIn("G1", json.loads(result)["reason"])
        self.session("activate", self.a, sid="host-B", expected=2)
        self.assertFalse(self.hook("stop_check"))
        self.session("activate", self.a, sid="host-B")
        self.session("deactivate", sid="host-B")

    def test_delayed_stop_preserves_a_new_activation_of_the_same_session(self):
        # Rebind exactly between policy evaluation and cleanup, without timing sleeps.
        driver = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import dispatch, stop_check
target = Path(sys.argv[2])
def rebind(run):
    if target != run:
        dispatch.scope.deactivate("host-A")
    dispatch.scope.activate("host-A", target)
    (target / "gate_request.json").write_text('{"gate":"G1"}', encoding="utf-8")
    if sys.argv[3] == "error":
        raise OSError("forced policy error")
    return None
stop_check.reason = rebind
dispatch.main("stop_check.py")
"""
        event = json.dumps(dict(session_id="host-A", hook_event_name="Stop")).encode()
        for target in (self.a, self.b):
            for outcome in ("allowed", "error"):
                with self.subTest(run=target.name, outcome=outcome):
                    self.session("activate", self.a)
                    proc = subprocess.run([*PY, "-c", driver, DISPATCH.parent, target, outcome],
                                          cwd=self.home, env=self.env, input=event, timeout=20, capture_output=True)
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertEqual(b"forced policy error" in proc.stderr, outcome == "error")
                    self.assertIn("G1", self.hook("stop_check"))
                    self.hook("gate", "Bash", expected=2, command="bq query 'SELECT 1'")
                    self.session("deactivate")
                    (target / "gate_request.json").unlink()

    def test_stop_with_two_damaged_records_preserves_ownership(self):
        self.session("activate", self.a)
        binding, = (self.home / "sessions").glob("*.json")
        marker = self.a.with_name(f".{self.a.name}.query-trail-owner")
        lease = marker.read_bytes()
        for bad in (b"{", b"\xff"):
            with self.subTest(data=bad):
                claim = binding.with_suffix(".claim")
                binding.write_bytes(bad)
                claim.write_bytes(bad)
                event = dict(session_id="host-A", hook_event_name="Stop")
                proc = subprocess.run([*PY, DISPATCH, "stop_check.py"], env=self.env, cwd=self.home,
                                      input=json.dumps(event).encode(), capture_output=True, timeout=20)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertFalse(proc.stdout)
                self.assertIn(b"Could not detach", proc.stderr)
                self.assertNotIn(b"Traceback", proc.stderr)
                self.assertEqual(marker.read_bytes(), lease)
                self.assertEqual(binding.read_bytes(), bad)
                self.assertEqual(claim.read_bytes(), bad)
                self.hook("gate", "Bash", expected=2, command="git status")

    def test_only_direct_checker_for_this_plugin_and_run_can_mark_dispatch(self):
        self.session("activate", self.a)
        self.env["RUN"] = str(self.a)
        call = f'python "{SESSION}" check --run-dir "{self.a}"'
        other = self.home / "session.py"
        other.write_text("raise SystemExit(0)\n", encoding="utf-8")
        for fake in ("echo session.py check", "echo " + call, "true || " + call, call + " && echo ok",
                     call + " --help", call + " --session-id host-B", call + f' --run-dir "{self.b}"',
                     call.replace(str(self.a), str(self.b)), call.replace(str(SESSION), str(other)),
                     call.replace(str(self.a), "$RUN"), call.replace("python ", "python -c "),
                     call.replace("python ", "python -m "), call.replace("python ", "python -V ")):
            with self.subTest(command=fake):
                payload = dict(session_id="host-A", hook_event_name="PreToolUse", tool_name="Bash",
                               tool_input={"command": fake})
                p = subprocess.run([*PY, DISPATCH, "gate.py"], env=self.env, input=json.dumps(payload).encode(),
                                   capture_output=True, timeout=10)
                self.assertIn(p.returncode, (0, 2))
                self.assertFalse(list((self.home / "sessions").glob("*.seen")))
        self.session("check", self.a, expected=2)
        for tool, prefix in (("Bash", '"$QT_PY" -I -X utf8 -B'), ("PowerShell", "& $env:QT_PY -I -B"),
                             ("PowerShell", "py -3"), ("Bash", "python3")):
            with self.subTest(tool=tool, launcher=prefix):
                self.session("activate", self.a)
                good = f'{prefix} "{SESSION}" check --session-id host-A --run-dir="{self.a}"'
                self.hook("gate", tool, command=good)
                self.assertFalse(list((self.home / "sessions").glob("*.checked")))
                self.session("check", self.a)
                self.assertEqual(len(list((self.home / "sessions").glob("*.checked"))), 1)

    def test_late_pre_tool_hooks_refuse_a_changed_session_before_running_policy(self):
        driver = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import dispatch
real = dispatch.importlib.import_module
def delayed(name):
    policy = real(name)
    dispatch.scope.deactivate("host-A")
    dispatch.scope.activate("host-A", Path(sys.argv[2]))
    policy.main = lambda: Path(sys.argv[3]).touch()
    return policy
dispatch.importlib.import_module = delayed
dispatch.main(sys.argv[4])
"""
        for handler, tool in (("gate.py", "Bash"), ("edit_guard.py", "Edit")):
            with self.subTest(handler=handler):
                self.session("activate", self.a)
                called = self.home / "policy-called"
                event = dict(session_id="host-A", hook_event_name="PreToolUse", tool_name=tool,
                             tool_input={"command": "git status", "file_path": str(self.a / "notes.md")})
                self.execute(["-c", driver, DISPATCH.parent, self.b, called, handler], event, expected=2)
                self.assertFalse(called.exists())
                self.session("activate", self.b, sid="host-B", expected=2)
                self.session("deactivate")

    def test_delayed_gate_cannot_write_a_receipt_after_reactivation(self):
        self.session("activate", self.a)
        driver = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import dispatch, gate
def rebind():
    dispatch.scope.activate("host-A", Path(sys.argv[2]))
    raise SystemExit(0)
gate.main = rebind
dispatch.main("gate.py")
"""
        command = f'python "{SESSION}" check --run-dir "{self.a}"'
        event = dict(session_id="host-A", hook_event_name="PreToolUse", tool_name="Bash",
                     tool_input={"command": command})
        self.execute(["-c", driver, DISPATCH.parent, self.a], event, expected=2)
        self.assertFalse(list((self.home / "sessions").glob("*.seen")))
        self.session("check", self.a, expected=2)
        self.hook("gate", "Bash", command=command)
        self.session("check", self.a)

    def test_launch_from_an_agent_never_starts_a_child(self):
        # Replace the launcher with a harmless stand-in. No CLI or credentials needed.
        driver = """
import sys
sys.path.insert(0, sys.argv[1])
import session
session.codex_cli = lambda: ["test-only"]
session.subprocess.call = lambda args: 99
sys.argv = ["session.py", "codex"]
raise SystemExit(session.main())
"""
        markers = ("CLAUDECODE", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID")
        clean = {k: v for k, v in self.env.items() if k not in markers}
        for marker in (*markers, None):
            with self.subTest(marker=marker):
                env = {**clean, marker: "test-host"} if marker else clean
                child = subprocess.run([*PY, "-c", driver, SESSION.parent], cwd=self.home,
                                       env=env, capture_output=True, timeout=20)
                self.assertEqual(child.returncode, 2 if marker else 99, child.stderr)
                if marker:
                    self.assertIn(b"outside", child.stderr)

    def test_warehouse_entry_points_require_a_completed_check(self):
        import ast

        # Keep this list in sync with every CLI that imports the warehouse client.
        scripts = set()
        for path in SESSION.parent.glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
                if isinstance(node, ast.ImportFrom) and (node.module == "lib.bq" or
                        (node.module == "lib" and any(alias.name == "bq" for alias in node.names))):
                    scripts.add(path.name)
        self.assertIn("preflight.py", scripts)
        for name in scripts:
            tree = ast.parse((SESSION.parent / name).read_text(encoding="utf-8-sig"))
            entries = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                       and isinstance(n.func, ast.Attribute) and n.func.attr == "enter"]
            self.assertTrue(entries, name)
            for call in entries:
                self.assertTrue(any(arg.arg == "warehouse" and isinstance(arg.value, ast.Constant)
                                    and arg.value.value is True for arg in call.keywords), name)
        def command(name):
            return f'python "{SESSION.parent / name}" --run-dir "{self.a}"'
        check = f'python "{SESSION}" check --run-dir "{self.a}"'
        probe = command("preflight.py")
        self.hook("gate", "Bash", command=probe)
        self.session("activate", self.a)
        self.hook("gate", "Bash", sid="host-B", command=probe)
        self.hook("gate", "Bash", command="git status")
        for script in sorted(scripts):
            with self.subTest(script=script):
                self.hook("gate", "Bash", expected=2, command=command(script))
        self.hook("gate", "PowerShell", expected=2, command=check + "; " + probe)
        self.hook("gate", "Bash", expected=2, command=f'python -m scripts.preflight --run-dir "{self.a}"')
        self.hook("gate", "PowerShell", command=check)
        # A pre-tool event can be followed by cancellation or a failed check.
        self.session("check", self.b, expected=2)
        self.hook("gate", "Bash", expected=2, command=probe)
        self.session("check", self.a)
        for script in sorted(scripts):
            with self.subTest(confirmed=script):
                self.hook("gate", "Bash", command=command(script))
        self.session("activate", self.a)
        self.hook("gate", "PowerShell", expected=2, command=probe)
        self.hook("gate", "Bash", command=f'python "{SESSION}" deactivate')
        self.session("deactivate")
        self.hook("gate", "Bash", command=probe)

    def test_warehouse_script_names_are_data_until_invoked(self):
        self.session("activate", self.a)
        script = SESSION.parent / "preflight.py"
        for verified in (False, True):
            if verified:
                self.hook("gate", "Bash", command=f'python "{SESSION}" check --run-dir "{self.a}"')
                self.session("check", self.a)
            for tool, display, search in [
                ("Bash", r"printf '%s\n'", "rg -F 'preflight.py' README.md"),
                ("PowerShell", "Write-Output", "Select-String -SimpleMatch 'preflight.py' -Path README.md"),
            ]:
                executable = 'python -I -X utf8' if tool == "Bash" else '& $env:QT_PY -I -B'
                actual = f'{executable} "{script}" --run-dir "{self.a}"'
                wrong = f'{executable} -m scripts.preflight --run-dir "{self.b}"'
                with self.subTest(tool=tool, checked=verified):
                    for data in [search, f"{display} 'preflight.py'", f'{display} "{script}"',
                                 f"{display} 'python -m scripts.preflight --run-dir other'",
                                 f"{display} '$(python preflight.py)'",
                                 'python -c "print(\'preflight.py\')"']:
                        self.hook("gate", tool, command=data)
                    self.hook("gate", tool, expected=2, command=f'{display} "$(python preflight.py)"')
                    self.hook("gate", tool, expected=2, command=search + "; " + wrong)
                    self.hook("gate", tool, expected=2, command=search + "\n" + wrong)
                    self.hook("gate", tool, expected=2, command=actual + "; " + actual)
                    self.hook("gate", tool, command=f"{display} 'split.py'; {actual}", expected=0 if verified else 2)
                    self.hook("gate", tool, command=f"{actual} | {display} 'run_steps.py'", expected=0 if verified else 2)
        self.session("deactivate")

    def test_unbound_writes_use_the_checked_physical_directory(self):
        alias = self.run_alias("manual alias", self.a)
        probe = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from lib import session_scope as scope
alias, target = map(Path, sys.argv[2:])
assert scope.command_run_path(alias) == target.resolve()
with scope.state_update(alias / "run_state.json") as dest:
    assert dest == target.resolve() / "run_state.json"
"""
        self.execute(["-c", probe, SESSION.parent, alias, self.a])

    def test_local_commits_recheck_the_exact_activation_under_lock(self):
        probe = """
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1])
from lib import session_scope as scope, runctx
sys.modules.setdefault("duckdb", SimpleNamespace(Error=RuntimeError))
run = Path(sys.argv[2])
prog, owner = sys.argv[3:]
scope.activate("host-A", run)
ap = runctx.base_parser(prog, "local commit")
args = ap.parse_args(["--run-dir", str(run)])
args.apply = True
args.redact_quoted = False
ap.parse_args = lambda argv: args
if owner != "same":
    scope.deactivate("host-A")
    scope.activate(owner, run)
events = []
original = scope._change_lock
@contextmanager
def observed():
    with original():
        events.append("enter")
        try:
            yield
        finally:
            events.append("exit")
scope._change_lock = observed
def write(a):
    events.append("commit")
    return 0
import io, contextlib
with contextlib.redirect_stderr(io.StringIO()):
    rc = runctx.run_cli_args(write, ap, [])
if owner == "same":
    assert rc == 0 and events == ["enter", "commit", "exit"], (rc, events)
else:
    assert rc == 2 and events == ["enter", "exit"], (rc, events)
scope.deactivate("host-A" if owner == "same" else owner)
"""
        for prog in ("decide.py", "close.py"):
            for owner in ("host-A", "host-B", "same"):
                with self.subTest(prog=prog, owner=owner):
                    self.execute(["-c", probe, SESSION.parent, self.a, prog, owner])

    def test_literal_bash_display_does_not_grant_a_receipt_or_hide_a_command(self):
        self.session("activate", self.a)
        check = f'python "{SESSION}" check --run-dir "{self.a}"'
        other = "python preflight.py --run-dir other"
        block = f"cat <<'TEXT'\n{other}\n{check}\nTEXT"
        self.hook("gate", "Bash", command=block)
        self.session("check", self.a, expected=2)
        for checked in (False, True):
            if checked:
                self.hook("gate", "Bash", command=check)
                self.session("check", self.a)
            for shown in [block, block + "\n", f'cat <<"TEXT"\n$({other})\nTEXT',
                          f"cat <<-'TEXT'\n\t{other}\n\tTEXT"]:
                self.hook("gate", "Bash", command=shown)
            for command in [block + "\n" + other, block + "\n" + other + "\nTEXT",
                            f"cat <<-'TEXT'\n\tTEXT\n{other}\nTEXT",
                            f"cat <<TEXT\n$({other})\nTEXT",
                            f"cat <<'TEXT' | {other}\nhello\nTEXT",
                            other + "\n" + block]:
                self.hook("gate", "Bash", command=command, expected=2)

    def test_substitutions_distinguish_escaped_examples_from_calls(self):
        self.session("activate", self.a)
        call = "python preflight.py --run-dir runs/A"
        for tool, display, escape in [("Bash", r"printf '%s\n'", "\\"), ("PowerShell", "Write-Output", "\x60")]:
            with self.subTest(tool=tool):
                self.hook("gate", tool, command=f'{display} "{escape}$({call})"')
                self.hook("gate", tool, command=f'{display} "{escape}{escape}$({call})"', expected=2)
                self.hook("gate", tool, command=f"{display} '$({call})'")
                self.hook("gate", tool, command=f"{display} \"'$({call})'\"", expected=2)
                self.hook("gate", tool, command=f'{display} "$(echo $({call}))"', expected=2)
        self.hook("gate", "Bash", command=f'echo "\\\x60{call}\\\x60"')
        self.hook("gate", "Bash", command=f'echo "\x60{call}\x60"', expected=2)

    def test_state_validation_and_write_share_the_handoff_lock(self):
        # Observe the actual CLI call order, without timing a concurrent process.
        self.session("activate", self.a)
        probe = """
from contextlib import contextmanager
import sys
sys.path.insert(0, sys.argv[1])
from lib import session_scope as scope, state
events = []
change, validate, update = scope._change_lock, scope.state_update_path, state._set
@contextmanager
def observed():
    with change():
        events.append('locked')
        try:
            yield
        finally:
            events.append('released')
def check(path):
    events.append('validate')
    return validate(path)
def write(path, args):
    events.append('write')
    return update(path, args)
scope._change_lock, scope.state_update_path, state._set = observed, check, write
rc = state._cli(['--state', sys.argv[2], 'set', '--status', 'in_progress'])
assert rc == 0 and events == ['locked', 'validate', 'write', 'released'], (rc, events)
"""
        path = self.a / "run_state.json"
        self.execute(["-c", probe, SESSION.parent, path])
        self.assertEqual(read(path)["phase_status"], "in_progress")
        self.session("deactivate")
        self.session("activate", self.a, sid="host-B")
        before = path.read_bytes()
        self.execute([SESSION.parent / "lib" / "state.py", "--state", path, "set", "--blocked", "late"], expected=2)
        self.assertEqual(path.read_bytes(), before)

    def test_checked_warehouse_command_must_target_its_own_run(self):
        self.session("activate", self.a)
        self.session("activate", self.b, sid="host-B")
        self.hook("gate", "Bash", command=f'python "{SESSION}" check --run-dir "{self.a}"')
        self.session("check", self.a)
        self.env.pop("RUN", None)
        for tool, launcher in [
            ("Bash", 'python "$PLUGIN/scripts/preflight.py"'),
            ("PowerShell", r'& $env:QT_PY "$env:PLUGIN\scripts\preflight.py"'),
            ("Bash", 'python -m scripts.preflight'),
            ("PowerShell", 'python -m scripts.preflight'),
            ("Bash", f'python "{SESSION.parent / "preflight.py"}"'),
            ("PowerShell", f'python "{SESSION.parent / "preflight.py"}"'),
        ]:
            with self.subTest(tool=tool, launcher=launcher):
                self.hook("gate", tool, command=f'{launcher} --run-dir "{self.a}"')
                self.hook("gate", tool, command=f"{launcher} --run-dir='{self.a.as_posix()}'")
                for args in ("", f'--run-dir "{self.b}"', f'--run-dir="{self.b}"',
                             f'--run-dir "{self.b}" --run-dir "{self.a}"', '--run-dir "$RUN"'):
                    self.hook("gate", tool, expected=2, command=launcher + " " + args)
                variable = "$env:RUN" if tool == "PowerShell" else "$RUN"
                for path, code in ((self.a, 0), (self.b, 2)):
                    self.env["RUN"] = str(path)
                    self.hook("gate", tool, expected=code, command=f'{launcher} --run-dir "{variable}"')
                del self.env["RUN"]

    def run_alias(self, name, target):
        # A Windows directory junction works without Developer Mode.
        folder = self.home / name
        if os.name == "nt":
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "New-Item -ItemType Junction -Path $env:QT_ALIAS -Target $env:QT_TARGET "
                 "-ErrorAction Stop | Out-Null"],
                env=dict(self.env, QT_ALIAS=str(folder), QT_TARGET=str(target)),
                capture_output=True, check=True, timeout=20,
            )
        else:
            folder.symlink_to(target, target_is_directory=True)
        self.assertTrue(folder.samefile(target))
        return folder

    def test_edits_through_a_run_alias_keep_the_same_file_rules(self):
        alias = self.run_alias("run alias", self.a)
        other = self.run_alias("other alias", self.b)
        nested = self.run_alias("runs/A/linked", self.b)
        self.session("activate", alias)
        self.hook("edit_guard", "Write", file_path=str(alias / "notes.md"))
        self.hook("edit_guard", "Edit", cwd=alias, file_path="drafts/notes.md")
        self.hook("edit_guard", "NotebookEdit", notebook_path=str(alias / "work.ipynb"))
        for path in (alias / "run_state.json", other / "notes.md", self.b / "notes.md",
                     nested / "notes.md", alias / "linked" / "notes.md"):
            self.hook("edit_guard", "Write", expected=2, file_path=str(path))
        patch = "*** Begin Patch\n*** Update File: notes.md\n*** Move to: "
        for dest, code in (("draft.txt", 0), ("run_state.json", 2), (str(other / "notes.md"), 2)):
            self.hook("edit_guard", "apply_patch", expected=code, cwd=alias,
                      command=patch + dest + "\n*** End Patch")
        self.session("deactivate")

    def test_every_existing_run_cli_validates_its_parsed_directory(self):
        # Discover the parsers independently. Only session.py owns activation itself.
        import ast

        direct = set()
        shared = set()
        for script in SESSION.parent.glob("*.py"):
            tree = ast.parse(script.read_text(encoding="utf-8"))
            for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
                if not isinstance(call.func, ast.Attribute) or not call.args:
                    continue
                option = call.args[0]
                if call.func.attr == "base_parser":
                    self.assertEqual(ast.literal_eval(option), script.name)
                    shared.add(script.name)
                elif (call.func.attr == "add_argument" and isinstance(option, ast.Constant)
                      and option.value == "--run-dir" and script != SESSION):
                    converters = [kw.value for kw in call.keywords if kw.arg == "type"]
                    self.assertEqual(len(converters), 1, script.name)
                    self.assertIsInstance(converters[0], ast.Attribute, script.name)
                    self.assertEqual(converters[0].attr, "cli_run_dir", script.name)
                    direct.add(script.name)
        self.assertEqual(len(direct), 14)
        self.assertEqual(len(shared), 14)
        self.assertTrue({"decide.py", "close.py", "view.py", "secret_scan.py"} <= shared)
        self.assertTrue({"split.py", "compat_suite.py", "reference_import.py"} <= direct)

    def test_expanded_command_paths_use_the_owner_and_pin_the_directory(self):
        self.session("activate", self.a)
        self.session("activate", self.b, sid="host-B")
        alias = self.run_alias("alias A", self.a)
        third = self.run_folder("C")
        probe = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from lib import runctx
import argparse
run, alias, other, unclaimed = map(Path, sys.argv[2:])
for name in ("decide.py", "close.py", "view.py", "secret_scan.py"):
    parser = runctx.base_parser(name, "synthetic command")
    if name in ("view.py", "secret_scan.py"):
        assert parser.parse_args(["--run-dir", str(other)]).run_dir == other
    else:
        assert parser.parse_args(["--run-dir", str(alias)]).run_dir == run
assert runctx.cli_run_dir(str(alias)) == run
for target in (other, unclaimed):
    try:
        runctx.cli_run_dir(str(target))
    except argparse.ArgumentTypeError as exc:
        assert "active run" in str(exc)
    else:
        raise AssertionError("destination outside this session accepted")
"""
        self.execute(["-c", probe, SESSION.parent, self.a, alias, self.b, third])
        self.env.pop("CODEX_THREAD_ID")
        state = SESSION.parent / "lib" / "state.py"
        before = (self.b / "run_state.json").read_bytes()
        self.execute([state, "--state", self.b / "run_state.json", "set", "--status", "in_progress"], expected=2)
        self.assertEqual(before, (self.b / "run_state.json").read_bytes())
        self.execute([state, "--state", third / "run_state.json", "set", "--status", "in_progress"])

    def test_decision_destination_after_shell_expansion(self):
        probe = subprocess.run([*PY, "-c", "from importlib.util import find_spec; "
                                "raise SystemExit(find_spec('duckdb') is None)"], env=self.env, timeout=10)
        if probe.returncode:
            self.skipTest("Decision integration needs the Query Trail DuckDB environment")
        third = self.run_folder("C")
        for run in (self.a, self.b, third):
            store_json(run / "gate_request.json", gate="G0b", phase="P0", reason="fixture")
            path = run / "run_state.json"
            store_json(path, **dict(read(path), phase_status="in_progress"))
        self.session("activate", self.a)
        self.session("activate", self.b, sid="host-B")
        alias = self.run_alias("decision B", self.b)
        self.env["RUN"] = str(self.a)

        def decide(run, code):
            self.execute([SESSION.parent / "decide.py", "--run-dir", run, "--gate", "G0b",
                          "--outcome", "accept", "--reason", "fixture", "--by", "test",
                          "--answer", "synthetic"], expected=code)

        def snapshot():
            return {p.relative_to(self.b): p.read_bytes() for p in self.b.rglob("*") if p.is_file()}

        before = snapshot()
        # The hook saw RUN=A. The shell passed B to the actual script.
        decide(self.b, 2)
        decide(alias, 2)
        decide(self.a, 0)
        self.assertTrue((self.a / "decisions.csv").is_file())
        self.env.pop("CODEX_THREAD_ID")
        decide(self.b, 2)
        self.env["CLAUDE_SESSION_ID"] = "unrelated"
        decide(alias, 2)
        decide(third, 0)
        self.assertEqual(before, snapshot())
        self.assertTrue((third / "decisions.csv").is_file())

    def test_recording_uses_only_the_active_run_state(self):
        script = SESSION.parent / "lib" / "state.py"
        alias = self.run_alias("active alias", self.a)
        wrong = self.run_alias("wrong alias", self.b)
        for folder in (self.a, self.b):
            path = folder / "run_state.json"
            store_json(path, **{**read(path), "phase_status": "in_progress"})
        untouched = (self.b / "run_state.json").read_bytes()
        self.session("activate", alias)
        reason = "preflight.py exit 2: cannot import google.cloud.bigquery"
        for tool in ("Bash", "PowerShell"):
            for folder, expected in ((self.a, 0), (alias, 0), (self.b, 2), (wrong, 2)):
                with self.subTest(tool=tool, folder=folder.name):
                    state = folder / "run_state.json"
                    cmd = f'python "{script}" --state "{state}" set --blocked "{reason}"'
                    self.hook("gate", tool, command=cmd, expected=expected)
        # Record errors even when the database engine cannot load. -S excludes site packages.
        for folder, code in ((self.b, 2), (wrong, 2), (alias, 0)):
            with self.subTest(actual=folder.name):
                self.execute(["-S", script, "--state", folder / "run_state.json", "set", "--blocked", reason],
                             expected=code)
        self.assertEqual((self.b / "run_state.json").read_bytes(), untouched)
        self.assertEqual(read(self.a / "run_state.json")["blocked_reason"], reason)
        self.assertFalse(self.hook("stop_check"))
        self.session("activate", self.a, sid="host-B")

    def test_recording_and_client_execution_are_separate_actions(self):
        self.session("activate", self.a)
        self.hook("gate", "Bash", command=f'python "{SESSION}" check --run-dir "{self.a}"')
        self.session("check", self.a)
        script = SESSION.parent / "lib" / "state.py"
        log = f'python "{script}" --state "{self.a / "run_state.json"}" set --blocked'
        client = f'python "{SESSION.parent / "preflight.py"}" --run-dir "{self.a}"'
        for tool in ("Bash", "PowerShell"):
            with self.subTest(tool=tool):
                self.hook("gate", tool, command=client)
                self.hook("gate", tool, command=f'{log} "preflight.py exit 2: no settings"')
                self.hook("gate", tool, expected=2, command=f'{log} "preflight.py exit 2: x"; {client}')
                self.hook("gate", tool, expected=2, command=f'{log} "preflight.py exit 2: $({client})"')
                self.hook("gate", tool, expected=2, command=f'{client}; {log} "preflight.py exit 2: x"')
                for folder, expected in [(self.a, 0), (self.b, 2)]:
                    text = f'python "{script}" --state="{folder / "run_state.json"}" set --status in_progress'
                    self.hook("gate", tool, command=text, expected=expected)

    def test_recording_a_literal_failure_is_not_a_warehouse_action(self):
        self.session("activate", self.a)
        state = SESSION.parent / "lib" / "state.py"
        record = f'python "{state}" --state "{self.a / "run_state.json"}" set --blocked'
        for tool in ("Bash", "PowerShell"):
            for reason in ('"preflight.py exit 2: missing settings"', "'run_steps.py exit 4: quota'",
                           '"preflight.py exit 2: cannot import google.cloud.bigquery"',
                           "'run_steps.py exit 1: bq query failed'"):
                with self.subTest(tool=tool, reason=reason):
                    self.hook("gate", tool, command=f"{record} {reason}")
            probe = f'python "{SESSION.parent / "preflight.py"}" --run-dir "{self.a}"'
            self.hook("gate", tool, expected=2, command=probe)
            self.hook("gate", tool, expected=2, command=f'{record} "preflight.py exit 2: x"; {probe}')
            self.hook("gate", tool, expected=2, command=f'{record} "preflight.py exit 2: x"; bq query "SELECT 1"')
            self.hook("gate", tool, expected=2, command=f'bq query "SELECT 1"; {record} "preflight.py exit 2: x"')
            self.hook("gate", tool, expected=2,
                      command=f'{record} "preflight.py exit 2: $(python run_steps.py)"')
        self.hook("gate", "Bash", command=f'python "{SESSION}" check --run-dir "{self.a}"')
        self.session("check", self.a)
        self.hook("gate", "Bash", command=f'{record} "warehouse_jobs.py exit 1: config missing"')
        self.session("deactivate")

    def test_warehouse_accepts_only_aliases_of_the_bound_run(self):
        alias = self.run_alias("run alias", self.a)
        other = self.run_alias("other alias", self.b)
        self.session("activate", alias)
        self.hook("gate", "Bash", command=f'python "{SESSION}" check --run-dir "{alias}"')
        self.session("check", alias)
        for tool in ("Bash", "PowerShell"):
            for target, code in ((self.a, 0), (alias, 0), (other, 2), (self.b, 2),
                                 (self.home / "missing", 2)):
                with self.subTest(tool=tool, target=target.name):
                    command = f'python "{SESSION.parent / "run_steps.py"}" --run-dir "{target}"'
                    self.hook("gate", tool, expected=code, command=command)
        self.session("activate", self.a, sid="host-B", expected=2)
        self.session("deactivate")

    def test_checked_cli_requires_identity_when_a_home_is_active(self):
        # Each warehouse CLI invokes this shared check before reading configuration.
        # Test it with literal expanded arguments. No client is constructed.
        driver = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from lib import session_scope as scope
try:
    scope.check_warehouse_run(Path(sys.argv[2]))
except scope.ScopeError as exc:
    print(str(exc))
    raise SystemExit(2)
"""
        def guard(run, expected=0):
            return self.execute(["-c", driver, SESSION.parent, run], expected=expected)

        guard(self.b)
        self.assertFalse((self.home / "sessions").exists())
        self.session("activate", self.a)
        self.session("activate", self.b, sid="host-B")
        self.assertIn("session.py check", guard(self.a, 2))
        self.hook("gate", "Bash", command=f'python "{SESSION}" check --run-dir "{self.a}"')
        self.session("check", self.a)
        for marker in ("CODEX_THREAD_ID", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
            with self.subTest(marker=marker):
                self.env[marker] = "host-A"
                guard(self.a)
                self.assertIn("not the active run", guard(self.b, 2))
                del self.env[marker]
        third = self.run_folder("C")
        # Removing the host identity and switching the target together must not
        # convert a checked warehouse command into a standalone invocation.
        for identity in (None, "host-C", "bad id"):
            if identity:
                self.env["CODEX_THREAD_ID"] = identity
            guard(self.b, 2)
            guard(third, 2)
        self.session("deactivate", sid="host-A")
        self.session("deactivate", sid="host-B")
        guard(third)

    def test_check_recovers_an_interrupted_confirmation(self):
        self.session("activate", self.a)
        check = f'python "{SESSION}" check --run-dir "{self.a}"'
        probe = f'python "{SESSION.parent / "preflight.py"}" --run-dir "{self.a}"'
        self.hook("gate", "Bash", command=check)
        proof, = (self.home / "sessions").glob("*.seen")
        checked = proof.with_suffix(".checked")
        record = read(next((self.home / "sessions").glob("*.json")))
        for damaged in (b"", b"partial", b"\xff", b"0" * 32):
            with self.subTest(size=len(damaged)):
                checked.write_bytes(damaged)
                self.hook("gate", "Bash", expected=2, command=probe)
                self.hook("gate", "Bash", command=check)
                self.session("check", self.a)
                self.assertEqual(checked.read_bytes(), record["nonce"].encode("ascii"))
                self.hook("gate", "Bash", command=probe)
        self.session("deactivate")
        self.assertFalse(list((self.home / "sessions").iterdir()))

    def test_damaged_state_detaches_on_stop(self):
        self.session("activate", self.a)
        (self.a / "run_state.json").write_text("{", encoding="utf-8")
        event = dict(session_id="host-A", hook_event_name="Stop")
        result = subprocess.run([*PY, DISPATCH, "stop_check.py"], env=self.env,
                                input=json.dumps(event).encode(), capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0)
        self.assertNotIn(b'"decision": "block"', result.stdout)
        self.hook("gate", "Bash", command="git status")
        self.assertFalse(list((self.home / "sessions").iterdir()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
