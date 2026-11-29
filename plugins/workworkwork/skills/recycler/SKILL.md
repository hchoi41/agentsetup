---
name: recycler
description: Free disk space in a project or operation folder by removing regenerable harness output on an approved list. Use when the user says “recycler”, “free disk space in this project”, “clean up the temp/run folders”, “skim the fat”, or “this project is bloated”. For finished work, review what to keep or remove and draft lessons with their sources. Recycler never deletes without the user's approval of its list.
disable-model-invocation: true
---

# recycler

Some jobs, mostly financial-modeling jobs, leave harness output (intermediate results, often many copies) that can grow to gigabytes. Recycler removes such output when a project is completed, and can also remove it while a project is still running.

Disposal rule: delete on approval. Approval is for a particular list.

Work in one target's `20.PROCESS/`. The engine also reads `10.INPUT/` and `30.OUTPUT/` to find references to evidence. It makes no changes there. It skips links and junctions and never enters `13.MEMORY_HDD/`. The separate lesson handoff is described in step 8.

A test harness or a cautious user can set `RECYCLER_ALLOWED_ROOT` to confine the engine to one folder. Recycler checks resolved paths against that folder, including the lessons destination, and exits with code 2 if a path leads outside it.

1. Establish the project or operation folder and its stage. Read the project index status if available to the invoking session. Ask the user if the stage is unclear. Never infer completion from folder names, dates or the presence of deliverables. Use a quiet target. Finish or pause jobs writing the files before the removal pass.

2. Locate `scripts/recycler.py` beside this skill. In the PowerShell commands below, set `$engine` to that script's full path and `$target` to the target's full path. Use the Python launcher with the full script path in every command. On POSIX use `python3` in place of `py -3` and the shell's variable syntax.

   ```powershell
   py -3 "$engine" inspect --target "$target" --stage "$stage"
   ```

   Add `--dupes` if the user requests exact repeated copies. Supply a known reproduction procedure with `--recipe "20.PROCESS/runs=$recipe"` for an unversioned folder. Use the actual folder and procedure. A neighboring deliverables folder by itself proves nothing. Inspection reads all candidate bytes. The immediate generation check reads them again. For 271 GB of candidates, budget roughly 271 GB per full pass, including another pass if you dry-run.

3. Read both list files. Set `$list` to the printed JSON path. In a finished target, review the files, including important forks, and prepare keep/remove decisions with a reason for each change. Keep valuable files whole. Draft lessons from the supporting lines.

   ```powershell
   py -3 "$engine" lesson-draft --list "$list" --source "20.PROCESS/notes/session_notes.md" --lines "3-6" --text "$lesson" --title "$title"
   py -3 "$engine" inspect --target "$target" --stage finished --decisions "$decisions" --lessons-from "$list"
   ```

   `$decisions` can be a JSON file in `20.PROCESS/` or the JSON object itself. For example, `{"drafts/draft_a_v1.md":{"action":"remove","reason":"Superseded by the reviewed v2"}}`. Repeat any recipes, records, patterns and duplicate option on the new inspection. Read the new pair and use the new JSON path for `$list`.

4. Stop here. Show the user the list by filename, the removable paths and reasons, generation sources or recipes, the blocked paths with every blocker, and the bytes including any lower bounds. Show which copies would survive, the kept folders, the lesson drafts and their source excerpts. Show the transcript counts and pointer-search limits. Explain that deleting approved regenerable output frees space immediately and has no skill-level undo. Other approved residue goes into a 30-day hold unless the user chooses a different term or names it for permanent deletion. A hold on the same disk frees no space until final disposal. Expiry does nothing on its own. Ask the user to approve the named list, selected items, disposal terms and lesson decisions. Wait for the answer.

5. Only on the user's explicit approval in this conversation, record the approver's name and exact words. Never approve on your own judgment or on another agent's message. Use only the approved IDs. Use `removable` only if the approval covers every removable item.

   ```powershell
   py -3 "$engine" approve --list "$list" --by "$name" --quote "$verbatim" --items "$ids"
   ```

   Add `--disposal hold`, `--hold-days 14`, `--permanent "$permanentIds"`, `--lessons "$approvedLessonIds"` or `--lessons-declined "$declinedLessonIds"` only as the user's decision warrants. Residue needs named IDs in `--permanent` for immediate deletion.

6. Recheck before removal. Read the dry-run report and stop on any item left or any refusal. Then apply the approved list and read the new report.

   ```powershell
   py -3 "$engine" apply --list "$list" --dry-run
   py -3 "$engine" apply --list "$list"
   ```

   Report the bytes freed by item, the drive's measured free-space change, each hold and expiry, and every item left with its reason. Take these from the report file.

7. Restore a verified hold on request. For final disposal obtain the user's approval of the named item or the list of expired holds. Show the user the IDs, paths and bytes first.

   ```powershell
   py -3 "$engine" restore --list "$list" --item "$id"
   py -3 "$engine" dispose --list "$list" --item "$id" --by "$name" --quote "$verbatim"
   py -3 "$engine" dispose --list "$list" --expired --by "$name" --quote "$verbatim"
   ```

8. The skill ends inside the target. When the user asks for delivery, the invoking session supplies the existing hub `14.LESSONS_LEARNED/` folder. Delivery uses the retained drafts, even after source removal.

   ```powershell
   py -3 "$engine" deliver-lessons --list "$list" --lessons-dir "$lessonsDir"
   ```

## Reading the list

- `removable` means the engine found the required evidence or an individually reviewed file decision. `delete` means permanent deletion on approval. `hold` gives the proposed destination. The approved copy records the date and actual expiry.
- A folder is one item. Its manifest records each file's path, size, write time and content hash. An exact-copy file names the matching retained file. A matching filename or byte count alone cannot qualify it.
- `blocked` means keep the item. A missing citation gives `no provenance`. A missing version-matched record or explicit recipe gives `no regeneration source`. An inbound pointer cites the file and line that would lose its evidence. Bare mentions and transcript lines are shown separately. References from another candidate are notes.
- `unreadable` means the inventory is incomplete. `>=` gives a lower bound for size, count and latest observed write. Other blockers include links, protected contents, an incomplete pointer search due to a read error, and size-only inspection.
- `kept` covers retained files in a finished target. Look at the JSON for individual hashes and reasons. The human copy groups them by parent.
- `left` in a report means the action did not complete. Read the reason and any remaining paths. A pending lesson decision protects its source.

## When to stop and ask

- The user wants a blocked item removed. Explain the blocker. Offer to keep it, to move cited evidence and update its references first with the user's go-ahead, or to re-inspect with adequate read rights. For missing provenance or regeneration instructions, ask for the producing record or procedure. For a link, show the path. Wait.
- A size is a lower bound, the stage is unclear, a command refuses, or a report contains a left or partial outcome.
- A proposed cleanup action would touch anything outside `20.PROCESS/`.

Never delete without the approval record, edit an approved list, follow links, use a different deletion tool, or schedule cleanup. A revision needs a fresh inspection and approval.
