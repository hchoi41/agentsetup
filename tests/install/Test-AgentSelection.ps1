# tests/install/Test-AgentSelection.ps1 - RETIRED 2026-11-30.
# This suite tested the agent-CLI selection guard through the legacy launchers orchestrate/Orchestrate.ps1 and
# orchestrate/Orchestrate2.ps1, which are now retired stubs. The tikitaka engine (python -m tikitaka run) runs the same
# guard, scripts/Assert-AgentCliSelection.ps1, before any provider call; that is covered by the engine's own tests
# (tests/tikitaka/test_launch_preflight.py and tests/tikitaka/test_selection_guard_real.py in the engine source).
param([string]$FixtureRoot)
Write-Host 'Test-AgentSelection.ps1 is retired: selection enforcement is now tested with the tikitaka engine tests (see this file''s header).'
exit 0
