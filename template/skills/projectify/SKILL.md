---
name: projectify
description: "Turn an operation into a project: switch it off, move its folder from 10.OPERATION to 01.PROJECT, take it off the operations dashboard, give it a firm deadline and acceptance criteria, and update PROJECT_INDEX.md. Use this skill whenever the user says 'projectify', 'turn this operation into a project', 'make this operation a project', 'this operation needs a deadline', 'make this a one-time project', 'wind this operation down', or any indication that ongoing, cyclical work has become a one-time endeavor with an end date. Starting new work as a project is start-project, not this skill; pausing an operation is its switch on the dashboard, not this skill. Always use this skill for the conversion — do not move an operation into 01.PROJECT or delete its dashboard row by hand without running this ceremony first."
disable-model-invocation: true
---

# Projectify Ceremony

This skill turns an operation into a project. Its counterpart is `operationalize`, which goes the other way.

## Project or Operation

A **project** is a one-time endeavor with a firm deadline. An **operation** is ongoing work — maintenance, anything cyclical — with a switch on `10.OPERATION/OPERATIONS_DASHBOARD.md`.

An operation becomes a project when it gets an end: its last cycle is set, or it turns into a one-time piece of work — a rebuild, a migration, a wind-down — that finishes on a date. The folder moves from `10.OPERATION/` to `01.PROJECT/` and returns to date-first naming: `weekly_digest_20261017_v0.03` → `20261017_weekly_digest`, with the same `10.INPUT`, `20.PROCESS` and `30.OUTPUT` inside. Preserve the original creation date and registry identity. Record the last operation name/version in the recipe and RAM so re-operationalizing reuses v0.03, or advances to v0.04 if the operation was deliberately revised, rather than resetting.

## Ceremony Steps

Execute these steps in order. Nothing is written or moved before the confirmation in Step 4.

### Step 0: Check the Layout

`01.PROJECT/` and `10.OPERATION/` must both exist at the workspace root. If either is missing, stop and tell the user.

### Step 1: Identify the Operation

Determine which operation is being converted. It must be a folder in `10.OPERATION/`.

If the user points at something else — loose files, an idea, a folder in `01.PROJECT/` — this is the wrong skill. Say so: "projectify" means turning an operation into a project, and new work is started with `start-project`. Offer that instead; do not switch to it unasked.

Display to the user:
- Operation name and folder
- Its switch, cadence and runner, from the dashboard (`scripts/operation_switch.ps1 status`)
- Latest RAM path, from PROJECT_INDEX.md

Ask: "Confirming: you're turning **{operation name}** into a project. Correct?"

### Step 2: Is It a Project?

Establish, from the conversation or by asking:

- **The one-time outcome** — what will be finished.
- **The deadline** — a date. A project has a firm deadline; if there is none, ask. Do not invent one, and do not convert without it.
- **What happens to the cycle** — it stops for good, or it pauses until the project is done.

If the cycle must keep running while one-time work happens beside it, do not projectify. The operation stays where it is, and the one-time work is a new project (`start-project`) that names the operation as an input.

If the user only wants the operation to stop for a while, run `scripts/operation_switch.ps1 off {operation_folder}`. If the script is unavailable, ask the user to switch the row OFF and report that as the remaining step.

### Step 3: Prepare (read only)

1. **Draft the acceptance criteria.** A project is checked against them when it closes. Draft them the way `start-project` does: concrete, checkable statements covering completeness, correctness, audience fit, format, function and constraints, taken from a reference document, an earlier project, or the conversation. Confirm the list with the user. Step 5 saves it.
2. **Find the paths that will break.** Search for the operation's current path — absolute, and `10.OPERATION/{operation_folder}` — in its own scripts and recipe, in the workspace `scripts/` folder, and in every runner. Record each hit with its file and line. Read `00.ABOUT/PROJECT_REGISTRY.json` to identify the converted entry and each other entry whose paths point into the folder being moved.
3. **List the runners** — each scheduled task, script trigger or agent task, with its device.
4. **Calculate the project name** with the bundled or workspace `scripts/operation_name.ps1 -Action ToProject -FolderName "{operation_folder}"`. Its `target` is `{project_folder}`. The helper writes nothing. A valid legacy date-first operation keeps its existing name; record it as legacy-unversioned only if its history confirms it has never had an operation version; malformed names or uncertain creation dates need an explicit mapping. Check the target is absent and that dashboard/registry references identify this one operation. Draft the last operation folder/version record for the recipe's `## Operation identity` section and RAM; write it only after Step 4 approval, before removing the suffix.

5. Resolve each helper independently by running it. Skip directory listings and file reads during helper resolution. Before running a command, replace `<this skill's folder>` with the absolute path shown as “Base directory for this skill” when the skill loads. Use forward slashes. Run one command per call from the workspace root, with no shell variables, `cd` or `&&` chains.
   For the checker, first run `python "<this skill's folder>/../../scripts/check_folder_policy.py" --help`. Only if Python reports that the script file does not exist, run `python "scripts/check_folder_policy.py" --help`.
   For the builder, first run `python "<this skill's folder>/../../scripts/build_address_index.py" --help`. Only if Python reports that the script file does not exist, run `python "scripts/build_address_index.py" --help`.
   In later commands, use the directory where that helper's `--help` succeeded for `<scripts>`. Tell the user a helper is missing only if both calls report that its script file does not exist. For any other error, report the error as returned.
   Check the name calculated by `operation_name.ps1` with `python "<scripts>/check_folder_policy.py" propose "<new root>" --from "<old root>"`. A listed root keeps its exemption if the slug and original date both match. A changed slug or date is a new root for the caps. Allow at most 40 characters for the whole new name and 25 after `YYYYMMDD_`, counting the type words, name and joining underscores. If over either cap without an exemption, shorten the slug, tell the user and propose again before the move.
6. Before creating any other file or folder, propose its path, including staging and layout folders. Report full-path and applicable nested-run warnings and proceed. If either helper is missing in both locations, tell the user. With no checker, verify the exemption and lengths by hand, warn above 240 characters of absolute path, apply the governance run warning and write the descriptions and any designated layout by hand.

### Step 4: Present the Conversion Plan (Confirmation Gate)

> **Projectify `{operation_folder}`**
>
> - **Outcome:** {what will be finished}
> - **Deadline:** {YYYY-MM-DD}
> - **Acceptance criteria:** `10.INPUT/{YYYYMMDD}_{slug}_acceptance_criteria_v{N}.md` — the specific write to operation input before the move
> - **The cycle:** {stops for good / pauses until the project is done}
> - **Runners:** {each one, with its device} — {deleted / disabled until the cycle resumes}
> - **Move and rename:** `10.OPERATION/{operation_folder}/` → `01.PROJECT/{project_folder}/`
> - **Identity:** {original creation date and last operation version retained in recipe/RAM}; registry slug preserved
> - **Paths that will break:** {each hit, or "none found"}
> - **Registry entries to update:** {name the converted entry and each other entry whose paths point into the folder being moved}. Do you approve edits to these entries? If you approve the conversion but decline the registry edits, the folder moves and you will need to update the listed entries yourself. The old row stays OFF, the runners stay disabled and the Step 7 status update waits until the move and repaired references are verified.
> - **Dashboard:** the row stays OFF. If you decline the registry edits, it stays OFF until you update the listed entries. Step 5.7 verifies the move and repaired references, then removes the row with the script. If the script is unavailable, you remove the row after verification.
> - **Index:** PROJECT_INDEX.md status → `active`, deadline set
>
> Proceed?

This gate is never skipped. Before starting Step 5, write the full conversion plan in your reply. On the "Registry entries to update" line, name the converted entry and every other entry whose paths point into the folder being moved. Skip the wait only if the user's earlier words answer both gate questions. "Treat every confirmation gate as auto" and "I approve the plan, including its registry edits" each approve both the conversion and the listed registry edits. Apply each answer as given. If the user approved the conversion but said no to the registry edits, follow the declined branch in Step 5.6. A task-only "go ahead" or "just do it" leaves the gate unanswered. Show the plan and wait for any answer still needed.

### Step 5: Convert
Before any action in this step, the Step 4 plan, with its Registry entries line, must already be in your reply. If it is not, write it now, then continue.

In this order:

1. **Switch it OFF first** — `scripts/operation_switch.ps1 off {operation_folder}` — so no cycle starts in the middle of the move. After the call, confirm that the dashboard row for `{operation_folder}` reads OFF. If you cannot set it OFF or confirm that it reads OFF, stop before the move, report the row's state (or that it could not be read) and ask the user to switch it OFF. If a cycle is running now, wait for it to finish.

2. **Disable the runners** in the plan. If the user declined the registry edits, leave the runners disabled. Otherwise, delete a runner only when the cycle stops for good; when it only pauses, disable it. Anything on another device or outside the workspace is the user's to do, or to confirm. A runner left behind is stopped by its gate once the row is gone, but it keeps firing and failing; list any that remain.

3. **Save the acceptance criteria** inside the folder, before it moves, as
   `10.INPUT/{YYYYMMDD}_{slug}_acceptance_criteria_v{N}.md` — `N` is the next free version if an earlier criteria file exists. This specific write is part of the conversion plan confirmed in Step 4; operation inputs otherwise remain read-only. Once the folder is under `01.PROJECT/`, agents may create and edit its input files and subfolders. Deleting an input file or folder requires the user's explicit permission. Preserve prior criteria versions and source provenance.

4. **Preserve operation lineage and set the recipe's `status` to `provisional`** in `20.PROCESS/RECIPE.md`. Retain or add the `## Operation identity` section with the previous operation folder/version, semantic name and original creation date. If a recipe is missing, write this known identity record without inventing its procedure. The recipe is checked again when the project completes.

5. **Move and rename the folder** `10.OPERATION/{operation_folder}/` → `01.PROJECT/{project_folder}/`. Recheck that the source is the intended folder, both resolved paths are inside the workspace, and the destination is absent. Move the whole folder without merging or overwriting; preserve its contents. If this session cannot move folders on the device (a cloud session), leave the move as one explicit instruction for the user or a local agent. If the folder has not moved, keep the dashboard row OFF and the runners disabled. In that case, record the pending move in RAM, preserve the preconversion index status, deadline and current path, report the exact remaining steps and **stop here**. Once the folder has moved, continue to Step 5.6. Do not perform the success status update in Step 7 until the move and live-reference repairs are verified.

6. **Fix the live paths and identity references** found in Step 3, including registry roots/output paths and current index links. Keep the adopted registry canonical slug, retaining the old/new names as aliases for the same identity. Preserve historical transcripts, old RAM and outputs. Anything outside the workspace needs the user's confirmation first.

   The hub's rules keep `00.ABOUT` read-only except for `PROJECT_INDEX.md`. The user curates the entries in `PROJECT_REGISTRY.json`. At the Step 4 confirmation gate, list the converted entry and every other entry whose paths point into the folder being moved. Ask the user once, as part of that plan, to approve the edits to those exact entries. Update only the listed entries and only after the user approves those edits. Change no other file under `00.ABOUT`. If the user approved the conversion but declined the registry edits, leave the registry untouched and keep the old row OFF and the runners disabled. In Step 5.7, verify that the target exists, the source is absent and the current paths that do not depend on the registry resolve. Skip the registry check and the row removal. Complete Steps 5.8 to 5.10 as written, then write the Step 6 RAM checkpoint and skip the Step 7 success status update. In the checkpoint and in the reply, name each registry entry that still points to the old path and the paths the user must repair. State that after the user updates them, Step 5.7 verifies the move and repaired references before removing the old row. Stop after that reply.

   The hub's conversion rule requires the live paths and dashboard key to change together on an approved conversion. The user edits the dashboard or requests an edit through `scripts/operation_switch.ps1`. The approved conversion is that request. Step 5.7 removes the old row with the script after it verifies the move and the repaired references.

7. **Verify the move and repaired references** before removing the old dashboard row: the target exists, source is absent and registry/current paths resolve. For the registry check, read `00.ABOUT/PROJECT_REGISTRY.json` with the Read tool, then use the Glob or Read tool to confirm that every root and output path of every listed entry resolves. Do not run `python -c` or any other command on the registry file. Keep the row OFF and runners disabled if verification fails. After verification succeeds, **remove the dashboard row** with `scripts/operation_switch.ps1 remove {operation_folder}`. If the script is unavailable, keep the row OFF, ask the user to remove it and report its removal as a remaining step.

8. After the move, carry the folder descriptions forward. Update the root `FOLDER.md` status to `active` and its key paths. Supply any missing root, `10.INPUT` or `20.PROCESS` description with one or two lines of purpose, status and key paths. An input description staged while the folder was an operation can now be placed in the project's writable `10.INPUT`. Carry `30.OUTPUT` intact and stage any missing or revised description at `<root>/20.PROCESS/folder_md_awaiting_max/30.OUTPUT/FOLDER.md` for the user. Report that destination as `awaiting the user`.

   After carrying the descriptions forward, run `python "<scripts>/check_folder_policy.py" scan` from the workspace root with no path argument to check every project and operation root. For each `missing_description` or `empty_description` finding on the converted root, fill in or stage the description as directed in this step, then run the scan again. Report every other finding on the converted root and every finding on another root to the user with the affected path and the remaining step. Report any finding that persists on the rescan the same way. Keep the folder at its new path and complete the approved live-reference repairs regardless of scan findings. If the checker is unavailable, tell the user the scan did not run and continue to Step 5.9.

9. Keep the address workbook that moved with the folder. If absent, run `python "<scripts>/build_address_index.py" backfill "<root>"` to create the base only, without overwriting. Record the current workbook path in the conversion RAM, or a to-do if the workbook and builder are both missing.

10. Keep any existing data-analysis layout. Only when the user says the work is data analysis, use `python "<scripts>/check_folder_policy.py" data-layout "<root>/20.PROCESS"` to supply missing `Static/Sandbox`, `Static/Live`, `Connected/Sandbox` and `Connected/Live` folders with `FOLDER.md` in both parents and all four children. Static holds saved extracts, Connected uses live connections, Sandbox holds trials and Live holds only actual output.

### Step 6: RAM Checkpoint

Create a new RAM version recording the conversion: old/new folder names, preserved creation date and last operation version for the next operationalization, the outcome and deadline, what happened to the cycle, which runners were deleted or disabled and which remain, which paths were fixed, where the acceptance criteria are, and anything left open.

### Step 7: Update PROJECT_INDEX.md

Update the row:
- Status → `active`
- Latest RAM path → the RAM from Step 6
- One-line summary → the one-time outcome
- Deadline → the date from Step 2

If the operation has no row, add one, as `start-project` does.

### Step 8: Confirm

Present a concise summary:

- New location: `01.PROJECT/{project_folder}/` (or: the move that is still to be done)
- Deadline
- Runners deleted or disabled, and any still to handle
- Paths fixed, and paths left for the user
- Whether the dashboard row was removed or remains OFF, and which PROJECT_INDEX.md and RAM updates were made. If the user declined the registry edits, name the entries they must update before Step 5.7 verifies the move and repaired references and removes the row with the script. If the script is unavailable, ask the user to remove the OFF row after verification.
- From here it is a project: `project-complete` closes it. If the cycle was only paused, `operationalize` puts it back when the project is done.

## Edge Cases

- **The user says "projectify" about something that is not an operation:** Say what the word means and offer `start-project` (Step 1).
- **The cycle must keep running:** Not this skill. The operation stays; the one-time work is a new project.
- **The user only wants a pause:** Follow the switch-OFF instruction in Step 2, including the user action if the script is unavailable.
- **The folder has no dashboard row:** It was already off — a folder without a row never runs. Skip Step 5.1 and the row removal in Step 5.7, and say so. Still verify the move and repaired references in Step 5.7.
- **A folder with this name already exists in `01.PROJECT/`:** Stop and ask.
- **The semantic name no longer fits** (its `type1` verb described the cycle): Keep the semantic name unless the user asks to change it; the format still returns to date first. The date stays the day the work started.
- **Returning to operation later:** use the recorded previous operation name with ToOperation; reuse that version for an unchanged operation, or add `-IncrementVersion` for a deliberate revision, preserving the date and identity. Never silently restart at v0.01.

## Bundled resources

- `scripts/operation_name.ps1` — read-only conversion and version calculation; also installed at the workspace script root.
