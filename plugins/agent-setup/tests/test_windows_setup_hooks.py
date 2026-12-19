"""Regression tests for the two warning-only Windows hooks."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest

HOOKS = Path(__file__).resolve().parents[1] / "hooks"


def commands():
    spec = json.loads((HOOKS / "hooks.json").read_text(encoding="utf-8"))
    return spec["hooks"]["PreToolUse"][0]["hooks"]


class WindowsSetupTests(unittest.TestCase):
    def test_batch_bytes_and_command_parity(self):
        batch = (HOOKS / "run_windows.cmd").read_bytes()
        self.assertTrue(batch.endswith(b"\r\n"))
        self.assertNotRegex(batch.replace(b"\r\n", b""), rb"[\r\n]")
        names = []
        for hook in commands():
            match = re.fullmatch(
                r'& "\$\{CLAUDE_PLUGIN_ROOT\}/hooks/run_windows\.cmd" ([a-z_]+\.py); exit \$LASTEXITCODE',
                hook["commandWindows"],
            )
            self.assertIsNotNone(match)
            filename = match.group(1)
            self.assertIn("/hooks/" + filename, hook["command"])
            self.assertIn(filename.encode("ascii"), batch)
            self.assertTrue((HOOKS / filename).is_file())
            names.append(filename)
        self.assertCountEqual(names, ["scrub_launch.py", "codex_sandbox.py"])

    @unittest.skipUnless(os.name == "nt", "native Windows shell")
    def test_warning_when_only_the_python_launcher_is_on_path(self):
        launcher = shutil.which("py.exe")
        if not launcher:
            self.skipTest("py.exe unavailable")
        directory = str(Path(launcher).parent)
        if shutil.which("python.exe", path=directory):
            self.skipTest("py.exe shares its directory with python.exe")
        ps = shutil.which("powershell.exe")
        if not ps:
            self.skipTest("Windows PowerShell unavailable")
        payload = {"hook_event_name": "PreToolUse", "tool_name": "PowerShell",
                   "tool_input": {"command": 'codex exec "check"'}}
        for hook in commands():
            with self.subTest(command=hook["commandWindows"]):
                path = str(HOOKS.parent).replace('`', '``').replace('$', '`$')
                cmd = hook["commandWindows"].replace("${CLAUDE_PLUGIN_ROOT}", path)
                run = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", cmd],
                                     env=dict(os.environ, PATH=directory), input=json.dumps(payload).encode(),
                                     capture_output=True, timeout=10)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertFalse(run.stderr)
                response = json.loads(run.stdout)
                self.assertTrue(response["systemMessage"])
                self.assertNotIn("permissionDecision", response["hookSpecificOutput"])


if __name__ == "__main__":
    unittest.main()
