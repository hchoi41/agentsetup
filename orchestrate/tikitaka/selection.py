"""Enforce the installer-owned agent CLI selection before provider contact."""
from pathlib import Path
import subprocess

from .preflight import PreflightError

INSTALLATION_ROOT = Path(__file__).resolve().parents[2]

# PowerShell recognizes straight and typographic single quotes as string delimiters.
_PS_SINGLE_QUOTES = str.maketrans({q: q * 2 for q in "'\u2018\u2019\u201a\u201b"})


class SelectionError(PreflightError):
    """A selection refusal must also suppress the auditor seat."""

    def __init__(self, message, returncode=1):
        super().__init__(message)
        self.returncode = returncode


def _ps_literal(value):
    return "'" + str(value).translate(_PS_SINGLE_QUOTES) + "'"


def run_guard(argv):
    return subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding="utf-8", errors="replace", check=False)


def check(job, hub: Path | None) -> str:
    root = INSTALLATION_ROOT
    hub = hub.resolve() if hub is not None else root
    guard = root / "scripts" / "Assert-AgentCliSelection.ps1"
    try:
        try:
            guard.lstat()
        except FileNotFoundError:
            for directory in dict.fromkeys((root, *root.parents, hub, *hub.parents)):
                state = directory / "00.ABOUT" / "AGENT_CLI_SETUP.json"
                try:
                    state.lstat()
                except FileNotFoundError:
                    continue
                raise SelectionError(f"Agent CLI selection state exists, but its guard is missing: {guard}. "
                                     "Repair the installation before running a job.")
            return "Agent CLI selection guard: none installed"
        if not guard.is_file():
            raise SelectionError(f"Agent CLI selection guard is not a file: {guard}")

        required = set()
        for role in job.roles.values():
            clis = [role.cli]
            replacement = role.extra.get("replacement")
            if isinstance(replacement, dict):
                clis.append(replacement.get("cli"))
            required.update(cli for cli in clis if cli in ("claude", "codex"))
        names = ",".join(_ps_literal(cli) for cli in sorted(required))
        command = (f"& {_ps_literal(guard)} -InstallationRoot {_ps_literal(root)} "
                   f"-HubRoot {_ps_literal(hub)} -RequiredClis @({names}); "
                   "if ($?) { exit 0 }; if ($LASTEXITCODE) { exit $LASTEXITCODE }; exit 1")
        result = run_guard(["pwsh", "-NoProfile", "-NonInteractive", "-Command", command])
    except OSError as e:
        raise SelectionError(f"Cannot check agent CLI selection using {guard}: {e}") from e

    summary = f"Agent CLI selection guard {guard} exited {result.returncode}"
    if result.returncode:
        raise SelectionError(f"{summary}: the saved agent CLI selection does not allow this job\n"
                             f"{result.stdout.strip()}".rstrip(), result.returncode)
    return summary
