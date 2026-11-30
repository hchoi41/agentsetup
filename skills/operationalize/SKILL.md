---
name: operationalize
description: "Turn a project into an operation: move its folder from 01.PROJECT to 10.OPERATION, turn its recipe into the standing procedure for each cycle, set its cadence and runner, give it an ON/OFF switch on the operations dashboard, and update PROJECT_INDEX.md. Use this skill whenever the user says 'operationalize', 'turn this project into an operation', 'make this an operation', 'make this recurring', 'this is ongoing now', 'run this every week', 'run this every month', 'put this on a schedule', 'keep this running', or any indication that one-time work has become maintenance or a repeating cycle. Closing a finished project is project-complete, not this skill. Always use this skill for the conversion — do not move a project into 10.OPERATION or add a dashboard row by hand without running this ceremony first."
disable-model-invocation: true
---

# Operationalize Ceremony

This skill turns a project into an operation. Its counterpart is `projectify`, which goes the other way.

## Project or Operation

A **project** is a one-time endeavor with a firm deadline. An **operation** is ongoing work — maintenance, anything cyclical. Some work starts as a project and becomes an operation: building the weekly digest is a project; sending it every Monday is an operation.

An operation is a **switch**. `10.OPERATION/OPERATIONS_DASHBOARD.md` lists every operation with its switch, and a run goes ahead only when its row says `ON`.

```
10.OPERATION/
├── OPERATIONS_DASHBOARD.md                 the summary — one row and one switch per operation
└── {operation_name}_{YYYYMMDD}_v0.01/     activity first; original creation date and operation version last
    ├── 10.INPUT/     what each cycle starts from
    ├── 20.PROCESS/   working files, and RECIPE.md — the procedure for one cycle
    └── 30.OUTPUT/    what each cycle delivers
```

## Folder identity

`20261017_build_weekly_digest` becomes `build_weekly_digest_20261017_v0.01`. Preserve the original creation date and semantic name unless the user also authorizes a semantic rename. The version belongs to the operation definition, not each run: deliberate revisions advance by one hundredth (`v0.09` → `v0.10`, `v0.99` → `v1.00`); routine cycles do not.

Use the bundled `scripts/operation_name.ps1` (or the identical workspace helper), which calculates names without moving or writing anything. Record creation date, current operation folder/version, previous operation folder if any, and source project folder in an `## Operation identity` section in `20.PROCESS/RECIPE.md` and the conversion RAM. Keep this lineage when projectifying. The registry canonical slug stays unchanged; folder names are paths/aliases, not new identities.

## Folder policy for conversions and revisions

Resolve each helper independently by running it. Skip directory listings and file reads during helper resolution. Before running a command, replace `<this skill's folder>` with the absolute path shown as “Base directory for this skill” when the skill loads. Use forward slashes. Run one command per call from the workspace root, with no shell variables, `cd` or `&&` chains.
For the checker, first run `python "<this skill's folder>/../../scripts/check_folder_policy.py" --help`. Only if Python reports that the script file does not exist, run `python "scripts/check_folder_policy.py" --help`.
For the builder, first run `python "<this skill's folder>/../../scripts/build_address_index.py" --help`. Only if Python reports that the script file does not exist, run `python "scripts/build_address_index.py" --help`.
In later commands, use the directory where that helper's `--help` succeeded for `<scripts>`. Tell the user a helper is missing only if both calls report that its script file does not exist. For any other error, report the error as returned.

After `scripts/operation_name.ps1` calculates the destination and before presenting it for approval, run `python "<scripts>/check_folder_policy.py" propose "<new root>" --from "<old root>"`. A listed root keeps its exemption through conversion or revision when the slug and original date both match. A changed slug or date is a new root for the caps. Allow at most 40 characters for the whole new name and 25 for the slug before `_{YYYYMMDD}_v`, counting the type words, name and joining underscores. If over either cap without an exemption, shorten the slug, tell the user and propose again before the move.

Before creating any other file or folder, propose its path, including any new `10.OPERATION/` container, staging folders and layout folders. Report full-path and applicable nested-run warnings and proceed. With no checker, verify the exemption and lengths by hand, warn above 240 characters of absolute path, apply the governance run warning and write the descriptions and any designated layout by hand.

After a successful move and before restarting runners:

- Carry existing descriptions forward. Set the root `FOLDER.md` status to `operation` and update its key paths. Supply any missing root or `20.PROCESS` description with one or two lines of purpose, status and key paths. Carry `10.INPUT` and `30.OUTPUT` intact. Stage missing or revised descriptions for either protected folder at `<root>/20.PROCESS/folder_md_awaiting_max/<subfolder>/FOLDER.md` for the user. Report each staged destination as `awaiting the user`.
- After carrying the descriptions forward, run `python "<scripts>/check_folder_policy.py" scan` from the workspace root with no path argument to check every project and operation root. For each `missing_description` or `empty_description` finding on the converted root, fill in or stage the description as directed above, then run the scan again. Report every other finding on the converted root and every finding on another root to the user with the affected path and the remaining step. Report any finding that persists on the rescan the same way. Keep the folder at its new path and complete the approved live-reference repairs regardless of scan findings. If the checker is unavailable, tell the user the scan did not run and continue with the remaining steps.
- Keep the address workbook with the folder. If absent, run `python "<scripts>/build_address_index.py" backfill "<root>"` to create the base only, without overwriting. Record the current workbook path in the conversion or revision RAM, or a to-do if the workbook and builder are both missing.
- Keep any existing data-analysis layout. Only when the user says the work is data analysis, use `python "<scripts>/check_folder_policy.py" data-layout "<root>/20.PROCESS"` to supply missing `Static/Sandbox`, `Static/Live`, `Connected/Sandbox` and `Connected/Live` folders with `FOLDER.md` in both parents and all four children. Static holds saved extracts, Connected uses live connections, Sandbox holds trials and Live holds only actual output.

## Ceremony Steps

Execute these steps in order. Nothing is written or moved before the confirmation in Step 4.

### Step 0: Check the Layout

`01.PROJECT/` must exist at the workspace root. If it is missing, the workspace is not on the project-first layout: stop and tell the user. `10.OPERATION/` and its dashboard may be missing; Step 5 creates them.

### Step 1: Identify the Project

Determine which project is being converted, and find its folder:

- In `01.PROJECT/` — continue. Show the project name and folder, its status and deadline in `PROJECT_INDEX.md`, and its latest RAM path, then ask: "Confirming: you're turning **{project name}** into an operation. Correct?"
- Already in `10.OPERATION/` — there is nothing to convert. For an explicitly requested operation revision, use **Version an existing operation** below; otherwise stop without incrementing.
- Not a project yet (loose files, or only an idea) — an operation is born as a project: setting it up is one-time work with a deadline. Offer `start-project`, and stop.

### Step 2: Is It an Operation?

Establish, from the conversation or by asking:

- **What repeats** — one cycle, in one sentence.
- **Cadence or trigger** — every Monday 08:00; on the 1st; whenever a new file arrives.
- **Runner** — what runs a cycle and on which device: a scheduled script (Windows Task Scheduler), a scheduled agent task, or an agent by hand when asked. Ask whether something is already running it today.
- **What one cycle takes in and delivers** — the files that arrive in `10.INPUT`, the files that land in `30.OUTPUT`.

If nothing repeats, this is not an operation. Stop, and point to `project-complete` if the work is finished. If only part of the project repeats, say which part and ask how to split it before going on.

### Step 3: Prepare (read only)

1. **The recipe.** An operation is a recipe run again and again. Read `20.PROCESS/RECIPE.md` if it exists, and note whether it is missing or older than the current outputs.
2. **The cycle section.** Draft the section that Step 5 will put directly under the recipe's header:

   ```markdown
   ## Each cycle
   - Gate: check the switch first; stop unless it is ON
   - Trigger: {cadence, or the event that starts a cycle}
   - Takes in: {what must be in `10.INPUT` before it starts}
   - Steps: {the step numbers below that repeat, in order}
   - Delivers: {the files in `30.OUTPUT`, with their naming pattern}
   - Proof it worked: {a check — one a script can run, where possible}
   - If it fails: {who is told, and what happens to the half-finished cycle}
   ```

3. **Still manual.** Per Execution Routing, a repeating step that a script could do is a script. List the repeating steps that are still done by hand or by judgment.
4. **The target name.** Run the read-only helper:
   ```powershell
   pwsh -NoProfile -File scripts/operation_name.ps1 -Action ToOperation -FolderName "{project_folder}"
   ```
   For a returning operation, read its recipe/RAM lineage and pass `-PreviousOperationFolderName "{previous_operation_folder}"` to reuse the recorded version instead of resetting to v0.01. Add `-IncrementVersion` only when this conversion includes a deliberate operation revision; show the chosen version in the plan. For a documented legacy operation that never had a version, omit the previous-name argument and begin v0.01; record that legacy-unversioned evidence. If records conflict, or a previously versioned operation has an unknown last version, resolve that before proceeding. Legacy or malformed names need an explicit source-to-target mapping; never invent a date from filesystem timestamps. Record the returned `target` as `{operation_folder}`. Check the destination, dashboard and registry for collisions or another active version of the same operation; do not skip a version automatically.
5. **The paths that will break.** Search for the project's current path — absolute, and `01.PROJECT/{project_folder}` — in the project's own scripts and recipe, in the workspace `scripts/` folder, and in every runner the user named. Record each hit with its file and line. Read `00.ABOUT/PROJECT_REGISTRY.json` to identify the converted entry and each other entry whose paths point into the folder being moved. A moved folder with a stale path in a scheduled script fails on a schedule, with nobody watching.

### Step 4: Present the Conversion Plan (Confirmation Gate)

> **Operationalize `{project_folder}`**
>
> - **One cycle:** {what repeats}
> - **Cadence:** {cadence or trigger}
> - **Runner:** {what runs it, on which device; whether it is running today}
> - **Recipe:** {exists / will be written} — gains the `## Each cycle` section, status `final`
> - **Move and rename:** `01.PROJECT/{project_folder}/` → `10.OPERATION/{operation_folder}/`
> - **Identity:** {original creation date, previous version or first conversion, new version}; registry slug preserved
> - **Paths that will break:** {each hit, or "none found"}
> - **Registry entries to update:** {name the converted entry and each other entry whose paths point into the folder being moved}. Do you approve edits to these entries? If you approve the conversion but decline the registry edits, the folder moves and you will need to update the listed entries yourself. The new row stays OFF, the runners stay disabled and the Step 7 status update waits until the move and repaired references are verified.
> - **Still manual:** {repeating steps not yet code, or "none"}
> - **Switch at start:** {ON / OFF}
> - **Index:** PROJECT_INDEX.md status → `operation`
>
> Proceed?

This gate is never skipped: the move changes paths other things depend on. Before starting Step 5, write the full conversion plan in your reply. On the "Registry entries to update" line, name the converted entry and every other entry whose paths point into the folder being moved. Skip the wait only if the user's earlier words answer both gate questions. "Treat every confirmation gate as auto" and "I approve the plan, including its registry edits" each approve both the conversion and the listed registry edits. Apply each answer as given. If the user approved the conversion but said no to the registry edits, follow the declined branch in Step 5.5. A task-only "go ahead" or "just do it" leaves the gate unanswered. Show the plan and wait for any answer still needed.

### Step 5: Convert
Before any action in this step, the Step 4 plan, with its Registry entries line, must already be in your reply. If it is not, write it now, then continue.

In this order:

1. **Stop what is running.** If a runner already runs this work, disable it now (do not delete it), and wait for a running cycle to finish. Anything on another device is the user's to do, or to confirm.

2. **Write the recipe.** If `RECIPE.md` is missing or older than the outputs, write it first with the recipe procedure of the `cloud-sync` skill (`references/recipe.md`), including its reverse-engineering check; without that skill, write the steps and the reason for each, then work backwards from `30.OUTPUT` to confirm every output is explained. Then insert the `## Each cycle` section from Step 3 and set the recipe's `status` to `final`. If the user wants to skip the recipe, do not convert: the recipe is the operation; without it there is only a folder in a different place.

3. **Add the dashboard row, switched OFF.**
   `scripts/operation_switch.ps1 add {operation_folder} -Cadence "{cadence}" -Runner "{runner}"`
   The script creates `10.OPERATION/` and the dashboard when they are missing. If the workspace has no `scripts/operation_switch.ps1`, copy this skill's `scripts/operation_switch.ps1` there first. If neither copy is available, keep the runners disabled, ask the user to add the row with its switch OFF and report the addition as a remaining step. Continue once the exact new row exists with its switch OFF. If it does not exist yet, record the pending row in RAM, keep the folder in `01.PROJECT/`, report the remaining step and stop here; resume at Step 5.4 once the row exists with its switch OFF.

4. **Move and rename the folder** `01.PROJECT/{project_folder}/` → `10.OPERATION/{operation_folder}/`. Recheck that the source is the intended folder, the resolved source/destination are inside this workspace, and the destination is absent; move the entire folder without merging or overwriting. Preserve its contents and record the old/new names in the recipe identity section. After the move, `10.INPUT/` has the operation-input access rule: read-only except for separately authorized writes. The project permission to create and edit input files does not carry into the operation. Deleting an input file or folder requires the user's explicit permission; approving conversion does not authorize deleting its inputs. If this session cannot move folders on the device (a cloud session), leave the move as one explicit instruction for the user or a local agent. If the folder has not moved, keep the switch OFF and the runners disabled. In that case, record the pending move in RAM, preserve the preconversion index status, deadline and current path, report the exact remaining steps and **stop here**. Once the folder has moved, continue to Step 5.5. Do not perform the success status update in Step 7 until the move and live-reference repairs are verified.

5. **Fix the live paths and identity references** found in Step 3, including registry root/output paths and current index links. Preserve the registry canonical slug; add old/new folder aliases only to that existing identity. Historical transcripts, old RAM and outputs retain their original paths. Anything outside the workspace needs the user's confirmation first.

   The hub's rules keep `00.ABOUT` read-only except for `PROJECT_INDEX.md`. The user curates the entries in `PROJECT_REGISTRY.json`. At the Step 4 confirmation gate, list the converted entry and every other entry whose paths point into the folder being moved. Ask the user once, as part of that plan, to approve the edits to those exact entries. Update only the listed entries and only after the user approves those edits. Change no other file under `00.ABOUT`. If the user approved the conversion but declined the registry edits, leave the registry untouched, keep the new row OFF and the runners disabled, and skip the Step 7 success status update. In a new RAM checkpoint and in the reply, name the entries the user must update and the paths to repair. State that after the user updates them, Step 5.6 verifies the move, repaired references and OFF gate before any runner is enabled. Stop here.

   The hub's conversion rule requires the live paths and dashboard key to change together on an approved conversion. The user edits the dashboard or requests an edit through `scripts/operation_switch.ps1`. The approved conversion is the user's request for item 3's `scripts/operation_switch.ps1 add`, which adds the row for the new operation folder with its switch OFF. Do not add the row again.

6. **Put the gate in every runner.** Verify the target exists, the source is absent, the exact new dashboard row is OFF, registry/current links resolve, and the gate returns OFF before enabling a runner again. For the registry check, read `00.ABOUT/PROJECT_REGISTRY.json` with the Read tool, then use the Glob or Read tool to confirm that every root and output path of every listed entry resolves. Do not run `python -c` or any other command on the registry file. Leave the runner disabled if any reference is unresolved. A run checks its switch before it does anything else:
   - A PowerShell script — its first lines:
     ```powershell
     $global:LASTEXITCODE = 4
     & '{workspace}\scripts\operation_switch.ps1' check '{operation_folder}'
     if ($LASTEXITCODE -eq 3) { exit 0 }                # switched OFF: stop quietly
     if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }    # cannot tell: stop, and let the scheduler show a failed run
     ```
   - A Python script — its first lines:
     ```python
     import subprocess, sys
     gate = subprocess.run(["powershell", "-NoProfile", "-File", r"{workspace}\scripts\operation_switch.ps1", "check", "{operation_folder}"])
     if gate.returncode == 3:
         sys.exit(0)                    # switched OFF: stop quietly
     if gate.returncode != 0:
         sys.exit(gate.returncode)      # cannot tell: stop loudly
     ```
   - A scheduled agent task — its first instruction: "Read `10.OPERATION/OPERATIONS_DASHBOARD.md`. Continue only if exactly one row names `{operation_folder}` and its Switch cell is `ON`. If it is `OFF`, stop quietly. In every other case — no row, two rows, a file you cannot read — stop and report that the switch could not be read."
   - An agent running a cycle by hand — it runs the same check first.

   Runs never write to the dashboard. It is one hand-edited, synced file; automated writers create conflict copies.

7. **Switch it ON**, if the plan said so: `scripts/operation_switch.ps1 on {operation_folder}`.

### Step 6: RAM Checkpoint

Create a new RAM version recording the conversion: the source/target folder names, preserved creation date and operation version/lineage, what one cycle is, the cadence, the runner and its device, where the gate was added, which paths were fixed, what is still manual, and anything left open (a deferred move, a runner on another device).

### Step 7: Update PROJECT_INDEX.md

The row stays — session skills find the RAM through it. Update:
- Status → `operation`
- Latest RAM path → the RAM from Step 6
- One-line summary → what one cycle is, and its cadence
- Deadline → empty

Do not copy the switch state here. The dashboard is the only place it lives.

### Step 8: Confirm

Present a concise summary:

- New location: `10.OPERATION/{operation_folder}/` (or: the move that is still to be done)
- Switch: ON or OFF. The user can edit the cell in `OPERATIONS_DASHBOARD.md` or request a change through `scripts/operation_switch.ps1 on|off {operation_folder}`.
- Cadence and runner
- Where the gate was added, and any runner that still lacks it
- Paths fixed, and paths left for the user
- PROJECT_INDEX.md and RAM updated

## Edge Cases

- **The project cannot yet complete one cycle:** Finish it first, or convert with the switch OFF. An operation that has never run clean is not switched on.
- **A folder with this name already exists in `10.OPERATION/`:** Stop and ask.
- **The runner lives on another device:** Use the local row from Step 5.3 and hand the user the gate lines for that device. Say plainly that the runner is not gated until those lines are in place.
- **The workspace is not synced between devices (a local hub):** Its dashboard governs only what runs from that device. Say so when the runner is elsewhere.
- **The user wants to pause an operation:** That is the switch — `OFF`. Not this skill, and not `projectify`.
- **The dashboard has rows without folders, or folders without rows:** `scripts/operation_switch.ps1 status` lists them. A folder without a row never runs.

## Version an existing operation

Only use this when the user requests a new revision of the operation itself. Calculate the exact next name with `scripts/operation_name.ps1 -Action NextVersion -FolderName "{current_operation_folder}"`. For a legacy date-first operation, use `-Action ToOperation` for its first v0.01 name, preserving its original date. Prepare the revision, old/new names and every live path/dashboard change for approval. Under the registry rule in Step 5.5, name the revised entry and every other entry with paths into the folder in the revision plan, edit the listed entries only if the user approves those edits, and follow this section's instructions for keeping both rows OFF and runners disabled if the user declines them. An existing destination or another active lineage is a collision, not an automatic version skip.

Use `scripts/operation_switch.ps1` for every approved dashboard edit in the revision. If the script is unavailable, pause at the pending edit, ask the user to make it and report it as a remaining step. If removal is pending, keep the old row OFF until the user removes it.

After approval: switch the old row OFF, disable its runner and finish any active cycle; preserve the prior recipe, update the recipe identity/version; add the new row OFF; verify resolved paths are inside the workspace and move/rename the whole folder without overwriting; fix current paths, registry references and runner gate keys; remove the old dashboard row only after the move succeeds. Record a RAM checkpoint and update the index. Restore the approved switch state only after validation. If any step fails or a move is deferred, keep both rows OFF and runners disabled, report the exact completed/remaining steps, and never claim the revision is active. Do not rewrite history or duplicate the folder tree for each cycle.

## Bundled resources

- `scripts/operation_switch.ps1` — the switchboard script, for a workspace that does not have it in its own `scripts/` folder yet (Step 5.3). Runs under Windows PowerShell 5.1 and PowerShell 7.

- `scripts/operation_name.ps1` — read-only name calculation and exact hundredth increments; also installed at the workspace script root.
