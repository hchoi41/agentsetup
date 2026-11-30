# Conducting a tikitaka job

Jobs are hand-conducted under the tikitaka role charter (`docs/tikitaka_role_charter.md`) until a preset trial passes on your machine. After that, run them with the engine in `orchestrate/tikitaka/`. Take each seat's model and effort from your preset or the job input, never from code. Engine manual: `orchestrate/tikitaka/README.md`.

## The legacy launchers are retired

`orchestrate/Orchestrate.ps1` and `orchestrate/Orchestrate2.ps1` are retired (2026-11-30). Each is now a stub that prints that it is retired and how a job is run now, and exits 1. `orchestrate/configs/_template_code_job.json` was the job format for those launchers; it is kept, marked retired, with model placeholders only.

## Tikitaka engine

`orchestrate/tikitaka/` is a Python engine (standard library only) that implements the role charter. Roles are assigned per job. A direct job config names builder, accuracy reviewer, cold reviewer, judge, orchestrator/PM and auditor; a preset needs at least one accuracy or cold reviewer, a judge and a builder or supplied artifact; researcher, the double-check pair, QA/QC and a source checker are optional, and no model is bound to a role. The judge rules every round and must agree to plan approval, milestones and finishing; reviews, verdicts, agreements, QC reports and decision records cross a validator (research, extension, consultation and audit text is used as written); workers run with an environment filtered by variable name (secret and provider names removed, other variables passed) unless the user grants more; reviewers are never cut off by default.

```powershell
cd orchestrate
python -m tikitaka profiles        # the agent profiles already on this machine, with login status
python -m tikitaka run --config <job.json> [--config-from-user] [--project <slug>] [--session <id>] [--follow-on <earlier run dir>]
python -m tikitaka decision --run <run dir> --record <file>   # validate a decide-or-issue-up record for a hand-conducted job
```

A team can come from a role preset: up to five files `preset-1.txt` to `preset-5.txt` in your settings folder (`~/.maxagent/tikitaka/presets/`), one line per role, `role | agent | model | effort`, written only by you; the template is `orchestrate/tikitaka/role-preset-template.txt`. Seats run under the agent profiles already set up on the machine (`~/.claude`, `~/.claude-<x>`, `~/.codex`, `~/.codex-<x>`); nothing user-specific ships in the package. If a named profile is missing or logged out, the run stops before any model is called. Usage, config keys and the run-directory layout: `orchestrate/tikitaka/README.md`. Tests: `python -m pytest tests/tikitaka`.

When you conduct seats by hand, start every vendor CLI with an allowlisted environment (not the session's own) and with an explicit sandbox for Codex.

## Escalation under commander's intent

Check at the source and proceed within intent and delegated authority. A tool-less seat names the source check for the conductor or a tool-enabled seat. Stop and issue up to the PM/conductor for a matter outside intent or authority, or for material uncertainty nobody can resolve by checking. An unnecessary issue-up is a defect, the same as a missed one. The PM/conductor is the user's chief of staff.

| `escalation.level` (rank) | escalates on `blocker` | sev | fires | Who decides under the charter |
|---|---|---|---|---|
| `commander` | `unachievable` — output can't be achieved as specified | 4 | immediately | The PM brings the user the evidence and the decision to change the required output, relax a requirement or end the job. |
| `secretary` | `design_change` — plan doesn't work in reality, needs redesign | 3 | after ≥ `minIterationsForDesign` (default 3) iterations | The PM can authorize a redesign that preserves the user's intent and falls within delegated authority. The user decides any change to the required outcome. |
| `chief_of_staff` | `scope_change` — needs a meaningful re-scope | 2 | when flagged | The PM settles changes within the scope the user delegated and brings any proposed change beyond it. |
| `general` | `unresolved` — agents + referee can't converge | 1 | at fix-loop exhaustion | The PM settles the disagreement from the evidence or commissions a source check. The user receives the decision only if it still needs their authority or material uncertainty remains after all available checks. |

The thresholds are cumulative. Each rank also catches every more severe blocker. In the legacy launcher `auto` caught nothing, and `secretary` needed `maxFix >= 2` to reach three iterations at the default threshold. Under the charter, a seat that reaches the limit of its authority stops there, even if iterations remain.
