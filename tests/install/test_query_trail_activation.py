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
