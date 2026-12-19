---
name: rename
description: "/query-trail:rename is the P10 procedure inside a verified Query Trail run. Max decides on each column. Apply names only to copies and verify lossless results."
disable-model-invocation: true
---

# rename (P10, Max only)

Purpose: give the deliverable and step outputs business names, one column at a time, on copies, with a check that the rename lost nothing. Runs in the main session because AskUserQuestion is unavailable in subagents.

Commands use `QT_PY`, `PLUGIN`, `RUN` as the run skill defines them.

## 1. State check (first action)

Continue inside the verified run after Max chooses to rename at P10.
Run `session.py check` by itself as defined by the run skill. Use the full, quoted absolute paths for the installed checker and its run directory, including the host session ID where required.
If called separately or detached, leave the files alone. Resume at P10 via the explicit run
skill and repeat activation and verification there. The rename command never attaches hooks.
Use the run skill's question and pause procedure when an in-turn question tool is unavailable.
After a verified answer, restore `state.py --state "<absolute path to run_state.json>" set --status in_progress`
before the phase check below. A pending question stays at `waiting_gate` until Max answers.

`"$QT_PY" -I -X utf8 -B "$PLUGIN/scripts/lib/state.py" --state "$RUN/run_state.json" check --phase P10` — exit 2: tell Max the run is not at P10 and stop.

## 2. Proposals

Read the deliverable columns from `manifest.json` (deliverable B) and, at levels 90 and 100, each retained step's columns. For each column propose one name: short, business words, no reserved prefix (`_TABLE_`, `_PARTITION`, `_FILE_`, `_ROW_TIMESTAMP`), no backtick, no edge space, at most 300 characters, unique under case folding.

## 3. Ask, one column at a time

Use `set --status waiting_gate` for each question. When Max answers, verify the session
again if the turn ended, then restore `set --status in_progress`. Keep G5 open until
the plan is complete. Ask Max to choose one option per column.

- **Accept** `<original>` → `<proposed>`
- **Keep** `<original>`
- **Skip all** (stop asking; every remaining column keeps its name)

Max may type his own name instead of the proposal. Never ask about two columns in one question.

## 4. renames.csv

Write `renames.csv` through the lib writer (never by hand-editing CSV text): columns `step` (manifest step name, or `B` / `A` for a whole query's deliverable), `original`, `proposed`, `decision` (`rename` or `keep`), `accepted_by` (Max), `accepted_at` (UTC). Only rows with `decision = rename`, a different name and both stamps count.

After all choices are explicit, record the gate once with `decide.py --run-dir "$RUN" --gate G5 --outcome approve --reason "<n> renames, <m> kept" --by Max --answer "<Max's words, verbatim>"` (or `--outcome skip` for Skip all before any rename).

## 5. Apply

Restore `set --status in_progress` before running the command. When returning from
a pause, check the session and existing G5 decision first. Do not record a duplicate
decision or change a name without an explicit answer.

`"$QT_PY" -I -X utf8 -B "$PLUGIN/scripts/rename_apply.py" --run-dir "$RUN"`

| Exit | Meaning | Next |
|---|---|---|
| 0 | `<stem>_renamed.csv` and `<stem>_renamed.sql` copies written; lossless (same value hash, rows, types; inverse map restores the names) | tell Max the files; back to the orchestrator (P11) |
| 1 | a lossy map: every renamed file this run wrote is removed; `rename_report.json` says why | show Max the reason; ask again for the colliding column |
| 2 | a collision or reserved name in a proposal, or state | fix that proposal with Max; rerun |

## Never

Rename an original file, rename without Max's answer for that column, or batch several columns into one question.

## Artifacts left

`renames.csv`, `*_renamed.csv`, `*_renamed.sql`, `rename_report.json`, decisions row G5.
