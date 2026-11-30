---
name: brain-sync
description: "Check that the user and agent understand the same task. Use on an explicit 'brain-sync' or 'repeat back', on 'are we on the same page' or 'we are not on the same page', when either side spots a leap in logic, or before starting work on an unclear task. Skip routine execution of an already clear task and use the session skills for handoff or resume."
---

# brain-sync

Return the same fixed report format on every call. This release ships no mod.

## Establish the context and recall names

Identify the project or operation the session is working in. Check the task's working folder and its ancestors for a folder containing all three directories `10.INPUT/`, `20.PROCESS/`, and `30.OUTPUT/`. Use the folder that owns the current work. Use its folder name for `{project}`, including when it is an operation.

In that context, read the latest `20.PROCESS/{YYYYMMDD}_{project}_brain_sync_names_v{N}.md` on every call, including across sessions. Match the current project or operation, then select the newest date and the highest numeric version on that date.

Let the user assign names to tasks and variables and ask for their meanings by name. Preserve the spelling and meaning the user supplied. Carry existing entries forward when the user adds or corrects one. If a requested name has no entry, say it is undefined.

On first use, create the names file in the active `20.PROCESS/`, even if the list starts empty. When the names change, write the complete updated list to a fresh version there. Otherwise reuse the latest version. Show the path actually used in every report. Without an active project or operation, keep names in the conversation and show `session-only`.

## Build the report

Quote the user's stated focus exactly, in its original language, and identify where the user said it, such as the opening request or a named section of a note. If no focus was stated verbatim, write `No focus stated verbatim`. Keep that field distinct from the purpose you infer.

Place the task in its larger context. Identify what takes priority, what outcome the user wants, how to recognize success, and which next step serves that outcome. Pair each task with the context that owns it. Mark any unresolved priority, success condition, or ownership as unconfirmed.

Start with an observation the user can inspect. Number each small step toward the claim and put its supporting fact, source passage, or test result beside it. If a link lacks evidence, mark the claim at that link as unconfirmed and identify the test that would settle it. Use the step numbers in conversation so the user can point to the first disagreement.

## Choose the format and pass the destination

Check for `drawio-drill-updown` and `learn-visual-animal`, both optional skills from `visual-animal`. Use the user's requested format, defaulting to HTML.

| Available skills | Renderer and actual format |
|---|---|
| Both | Route draw.io to `drawio-drill-updown` and HTML to `learn-visual-animal`. |
| One | Use the installed skill and its format. Name the missing skill in the report, even if the requested format is available. |
| Neither | Write a plain HTML page directly. Include every report field, the verbatim focus when given, the numbered steps up to the claim, and both missing skill names. Escape user text so quotes and markup display literally. |

Choose the output path **before** invoking the renderer. Use `.drawio` for draw.io and `.html` for HTML. For an implicit alignment check, use a fresh report version at the first applicable destination below.

| Session context | Report destination |
|---|---|
| Active project or operation | Its writable `20.PROCESS/{YYYYMMDD}_{project}_brain_sync_report_v{N}` plus the actual extension |
| No active project or operation, and the session's hub has a `workspaces/` folder | The hub's `workspaces/{YYYYMMDD}_brain_sync_report_v{N}` plus the actual extension |
| Neither folder exists for this session | `{YYYYMMDD}_brain_sync_report_v{N}` plus the actual extension in the current working folder. State in the report that the current working folder was used. |

Use the session's local date for `{YYYYMMDD}`. For each new report or names file, use the next unused numeric version for that date, context, and file type, starting at 1. Count both report extensions when choosing a report version. Create each new version without replacing an existing file. If another write takes the version first, re-read the latest names before merging name changes, or select the next report version for a report.

An explicit `brain-sync` call uses the same destinations unless the user names a different **report** destination. Honor that directory and any requested filename stem, using the actual format's extension. Names continue to follow the context rule above.

Pass the **exact resolved output file path**, the actual format, and the filled report template to the routed skill. Direct it to write the report at that path and preserve the field order. Use the same resolved path when writing fallback HTML yourself. On an implicit call, the only permitted writes, including those by the renderer, are the fresh report and, in an active project or operation, a new version of its names file when needed.

Verify the report exists at the stated path before reporting it as written. If a required destination is unwritable, return the report in chat and identify the failed write at its intended path.

## Fixed report format

Use these fields in this order in chat and in the file. Fill every field. Repeat task, name, and numbered step entries as needed.

```text
Context
<The larger task and the current project, operation, or session context>

Focus
“<Exact words>” — <where the user said them>
 
Priority
<What comes first>

Purpose
<Why the user is doing this task>

Success looks like
<The observable outcome or acceptance condition>

Next step and why
<One next step within the bigger task and why it advances that task>

Tasks and owning context
<Task> → <owning context>

Names
<name> → <meaning>
<Resolved names file path, or the word `session-only` when there is no active project or operation; always write this line, even when no names are defined>

Steps from evidence to claim
1. <Starting observation> — <supporting fact or test>
2. <Next checkable conclusion> — <supporting fact or test>
3. <Claim reached, or first unresolved link> — <supporting fact or test, or test still needed>

Output file
<Resolved report path> | <actual format> | <routed skill or plain HTML fallback> | Missing skills: <names or "none">
```
