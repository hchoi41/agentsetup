# Tikitaka Role Charter

**Version** v6.  
**Owner** the user of this installation.  
Seats exercise judgment. Code controls dispatch, gates, access to worker environments and run records. Implementation details below describe engine 1.3.0 (`orchestrate/tikitaka/`).

## 1. Purpose and scope

Tikitaka builds an artifact, reviews it against its specification and revises it from the judge's work list. This charter defines who does that work, what each role sees and returns, who may decide, and what evidence survives the run. A **role** is a responsibility. A **seat** is its assignment for a job. Roles are open. One agent may fill several roles in separate calls.

The job's brief, intent, boundaries and required output govern the work. Tool installation, lessons and release procedures have their own specifications.

## 2. Role assignment

the user may select a team with the job key `preset`, for example `"preset": "preset-1"`. Only the user writes their live presets. Agents may read them and present proposed text. Up to five files are recognized, `preset-1.txt` through `preset-5.txt`, under `~/.maxagent/tikitaka/presets/` by default. Five is the limit on recognized files. There is no cap on roles per file. `orchestrate/tikitaka/role-preset-template.txt` lists every built-in role, repeatable slots, the optional double-check pair and one example of an extension. Declare each extension's stage in the job, including an extension shown empty in a preset.

Write one line `role | agent | model | effort` per slot. Lines may repeat for primary accuracy reviewers, primary cold reviewers and declared extensions. The first keeps its name. Later slots get `_n2`, `_n3`, and so on, counting empty lines for that role. Other built-ins may appear once each. `_2` is reserved for the double-check pair. A line such as `researcher | | |` and an omitted known role both leave a role empty. Blank lines and text after `#` are ignored. A partly filled assignment, including one missing only effort, or an unresolvable preset entry rejects the preset before launch. The error identifies the offending line when there is one. The conductor receives the block for the user to correct.

**Resolution.** A discovered `claude` or `codex` profile name takes precedence over a case-sensitive agent alias in the user's settings-root `agents.txt` (`agent | cli | profile`). For that CLI, a case-insensitive display name in `models.txt` (`display name | cli | value`) resolves first. Otherwise a direct model value must match `[a-z0-9][a-z0-9._:-]*`. The CLI determines whether the value exists. Preset effort is lowercased, `extra high` and `x-high` become `xhigh`, and any other ordinary effort must consist of letters `a`–`z`. The CLI checks whether it supports the word. `ultracode` selects the Claude tool route and omits `--effort`. The user supplies models and efforts by preset or job input, never by a binding in code. Supply both explicitly for direct vendor jobs. A vendor seat without an effort is refused before launch (no default); the one exception is an explicit Claude `ultracode` seat, which needs no effort value and is launched without `--effort`.

Without a preset, use a `roles` object. It must contain `orchestrator`, `builder`, `accuracy_reviewer`, `cold_reviewer`, `judge` and `auditor`. Optional roles include `qa_qc`, `researcher`, `source_checker`, additional reviewer slots and the double-check pair. A preset may list QA/QC as an optional role. Each entry needs `seat` and `cli`. With a preset, assignments come from its filled lines. The job can supply role details such as tools, replacement or extension stage. Empty-role behavior is in §3. Direct seat aliases must be unique across role entries. Presets generate distinct aliases from agent and slot. A worker role held by the conductor's agent still runs in its own process. Cold reviews always start fresh. The judge runs separately from every reviewer.

| Job control | Meaning |
|---|---|
| `r` | Round within a milestone. Starts at 1 for each milestone. |
| Run-wide round | Counts milestone build/review rounds and an attempted QC fix across the whole run. Double-check duration and suitability use this count. |
| `v` | Artifact version. Increases across milestones and on acceptance of a QC fix (§6.3). The final deliverable is the last version adopted at finish. |
| `max_iterations` | Round cap per milestone, default 10. Supply a whole number from 1 to 12. A job without named milestones has one loop. |
| `max_run_rounds` | Round cap across the run, default 10. Supply a whole number from 1 to 12. Every milestone round and one optional QC fix pass count toward this limit. |
| `token_cap` | Optional run-wide token threshold. Checked before each milestone round. Calls already under way, agreements, optional QC and its fix, and audit can take the total past it. `null` means no token cap. The user sets any seat-specific limit. |

A job may declare an extension with `stage`, `receives`, `hands_off_to` and `instruction`. The accepted stages are `before_plan`, `build`, `review`, `verdict`, `after_loop`, `final`. Engine 1.3.0 dispatches extensions at the first three. Their actual inputs are the brief, plan and current artifact respectively. Before-plan output goes into research in the plan, build output goes to the builder, and review-stage output is recorded separately. To deliver another review to the judge, assign a repeated reviewer. `receives` and `hands_off_to` document the intended handoff. They do not program a new dispatch path.

## 3. Roles

### 3.1 Orchestrator / PM

The PM/conductor is **the user's chief of staff**. The conductor holds the user's intent, settles issue-ups within delegated authority and brings the user only matters that require their decision. The conductor receives the brief, job input and authorized live access. It plans the work, commissions isolated calls, routes evidence, conserves tokens, declares milestones, obtains judge agreement on major decisions and can consult the judge at any step. It supplies `plan.md`, task briefs, handoffs and any separately marked narrative in `process.md`. The plan lists planned functions and zero or more milestones.

In an engine run, internal code composes the plan and coordinates the job even if an external orchestrator assignment is listed. An empty preset line selects internal coordination. The PM session outside the engine starts the job and receives its issue-ups. The role can use a lower-capacity seat and consult the judge where the decision warrants it.

### 3.2 Researcher

When assigned, researches the brief and returns findings with a URL, file path or document reference for each claim. The conductor includes the findings in the plan for the builder. An empty researcher skips research.

### 3.3 Builder

Receives the plan, specification, sources, research and relevant additional inputs. Builds the artifact, then revises the current version against the judge's improvements list as its sole work list. Returns the complete artifact and a separate change note, with the item IDs, change and reason. Keep history, reviewer references and reasoning out of the artifact. The engine saves `artifacts/v<N>_<artifact_name>` and `artifacts/v<N>.changes.md`. Decisions go after the change note (§7). The conductor passes the artifact to the reviewers.

An empty builder can use a readable UTF-8 `artifact` from the job or a snapshot carried by a follow-on as v1. Without either, the job records `blocked: builder not assigned`. A supplied artifact covers one build. If a later round or milestone needs a builder, the job blocks then. A requested QC fix is skipped when the builder is empty (§6.3).

### 3.4 Accuracy reviewers

Check correctness against the artifact, spec and sources. Each returns a §7 review to the judge. Give each a fresh call, including an accuracy reviewer assigned to the same agent that built the artifact. `accuracy_reviewer`, `accuracy_reviewer_n2`, `accuracy_reviewer_n3`, and subsequent assigned slots run independently in every ordinary review round.

### 3.5 Cold reviewers

Read the current artifact and its spec with fresh eyes. Their task inputs exclude sources, research, build history, change notes, other reviews and prior versions. Each returns a §7 review to the judge. `cold_reviewer` repeats in the same way as `accuracy_reviewer`. Preserve the cold boundary when choosing any readable directories for a tool-enabled reviewer.

An empty primary or repeated reviewer is skipped. For a review round the engine records the empty slots as `not_run` and sends every valid assigned primary, repeated and active-pair review together to the judge. With no primary or repeated reviewer of either kind, the job records `blocked: no reviewer assigned` before dispatch. The optional pair alone cannot satisfy this gate. There is no unreviewed-verdict branch.

### 3.6 Double-checker

`accuracy_reviewer_2` and `cold_reviewer_2` form one optional pair. When active, both independently receive the same inputs as reviewers of their own kind. Each returns its own §7 review. All assigned reviewers can use the same or different models. Assignments are recorded. An inactive or empty pair is skipped when double-check is off. When it is on and either member is absent, the run escalates at review dispatch.

- **N iterations.** In a user-supplied job config, set `double_check.enabled`, `duration: {"type":"iterations","n":N}` and optionally `start_round` (default 1). Supply a positive `n`. The range is inclusive, from `start_round` through `start_round + n - 1`, across milestones. The engine ignores and logs an agent-supplied config block.
- **Session.** On a non-project job, the session settings may enable or disable double-check for runs using that session ID. A new session does not inherit it.
- **Project.** The project settings may enable or disable double-check across sessions of that project until `project-complete`. A different project does not inherit it.

Applicable project or non-project session settings take precedence over the job block, including an explicit disable. Code reads the state at review dispatch and writes the latest state to `double_check.json`, including source, applicable scope, milestone, local round and run-wide round. For session/project settings the recorded `start_round` is 1.

### 3.7 Judge

Assesses the plan, process, output and reviews. Receives the plan, process record, artifact, spec, sources, complete validated review set and prior verdicts. Decides every review item, can raise independent findings and returns a §7 verdict with reasons and the builder's work list. The conductor uses that verdict to continue or leave the loop. The judge also answers consultations, rules on major decisions and may rule on seat suitability. It accepts or refuses a candidate from the optional QC fix (§6.3). This is usually the job's highest-judgment seat. An empty judge records `blocked: judge not assigned` before dispatch.

### 3.8 QA/QC

QA/QC is an optional role a preset may list. When assigned, it reads the product once after the last milestone. It reports one pass or fail per planned function to the conductor and judge in `qa.json`. Include any test output QC needs in the submitted artifact. A pass requires a passage quoted from that artifact. Each failed function has a note and a kind of `real` or `cosmetic`. The engine records the failed functions in `qa_findings.json`. The report is advisory. After three invalid replies the engine records the last gate error, skips the fix and sends the artifact to ordinary finish agreement with notice that the QC report is unavailable.

When a job omits `qa_qc` or its preset leaves the line empty or absent, the final milestone agreement leads directly to `finish`. The finish evidence includes the final artifact and records that no QC role was configured.

### 3.9 Auditor

Explains the process and outcome to the user in `AUDIT.md`, with paths to the evidence. An assigned auditor receives a digest of the run records. An empty or internal auditor leaves the recorded-event fallback audit. The engine also falls back if the auditor raises an exception or supplies no text, and on stops that suppress further seat calls.

### 3.10 Source checker

`source_checker` is an optional, read-only, on-demand role. It receives the decision, spec and supplied sources. It visits the named source and reports the matching decision ID, whether it confirmed the decision, its located checks and its reason. Valid confirmation returns the evidence to the decision gate. For a real seat use a read-only Codex assignment or a Claude assignment with an approved checking tool. A Claude seat with no tools or with only `TodoWrite` cannot check sources. A `fake` checker supplies scripted observations in tests. An empty checker is skipped. If the code needs a source check and nobody can perform it, the job issues up.

Earlier role names map as follows. Planner is the orchestrator/PM. QC/QA is QA/QC. Evaluate/Assimilate/Consolidate is the judge. Double-checker is the separately activated second pair.

## 4. The loop

1. Preflight checks assignments, worker settings, tool routes and required logins. Run research and `before_plan` extensions if assigned. Internal coordination writes `plan.md`. Obtain `plan_approval`.
2. For each milestone, or once as `m1`, start its local round at 1. Run build extensions and build or install the supplied first artifact. Route any builder decisions. Dispatch all assigned reviewers in parallel, validate the complete set and check issue IDs. Run review extensions. Obtain and validate the judge's verdict on the full set.
3. A suitability ruling or code-routed issue-up ends the run at that point. Otherwise `improvement_necessary: "no"` ends the loop. `"yes"` sends the work list to the next build if the cap permits. A cap stop is recorded. It does not grant milestone or finish agreement.
4. Propose the milestone as reached and obtain `milestone_m<k>` agreement. After the last milestone agreement, an assigned QA/QC seat supplies one advisory reading. Handle a requested fix under §6.3. Obtain a separate `finish` agreement adopting the selected version, with the QC findings and fix disposition or the notice that a report was unavailable.
5. Write the digest and audit. They identify any cap stop, even if the job later finished.

## 5. Live-environment access

The conductor holds direct live-environment access by default. Workers, including worker roles filled by the conductor's agent, receive inputs the conductor supplies. Each vendor call starts as a fresh subprocess in a temporary working directory, with its prompt on stdin. The engine filters secret and provider environment-variable names. The adapter supplies the seat's resolved login profile separately. The manual lists the filter and launch flags.

Only the user can grant access to otherwise scrubbed variables. A grant names the roles and variables, and records its source and scope. Accepted sources are the user-typed `--override` flag and user-owned project or session settings outside the hub and run directory. A job-config override is rejected and logged. Relayed prompts and `overrides.json` cannot grant access. A CLI grant lasts one run. A project grant lasts until project completion. A non-project session grant applies to its session ID. At preflight the engine selects the applicable grants and writes `overrides.json`. Each call filters its environment with that run's selected grants. The audit should disclose their use.

Codex uses an explicit sandbox. Reviews, judge, QA, audit and source checks require `read-only`. On Windows the adapter selects `mxc`. Claude normally has no tools. A Claude reviewer or source checker may use the read-only tool route with named tools and job-supplied `read_dirs`. Ordinary tool seats and ultracode source checkers can select `Read`, `Glob` and `Grep`. An ultracode accuracy or cold reviewer, including a repeated slot or a member of the `_2` pair, also allows `Agent` and `Workflow` and defaults to all five. With `Workflow` selected, the prefix asks for agents and steps on the assigned seat model. Otherwise it asks for a direct review. The engine rejects a delegating review that reports output from more than one model, and narrowing `tools` to `Read`, `Glob` and `Grep` selects the direct review. The adapter enforces a tool-name allowlist and supplies directories to the CLI. Select sources consistent with the seat's role and authorization. The allowlist is not a filesystem sandbox.

## 6. Decisions

### 6.1 Major decisions need judge agreement

The types are `plan_approval`, `milestone` and `finish`. The conductor proposes an action with reasons. The judge agrees or disagrees on the evidence. `agreements/<key>_seq<N>.json` records `type`, `proposal` (`by: "orchestrator"`, `action`, `reasons`), `role: "judge"`, `model`, boolean `agree`, `reasons`, `seq` and `timestamp`. `milestone_m1` is a gate key for type `milestone`. A gate requires a valid proposal and the latest record for its key to say `agree: true`.

### 6.2 Judge disagrees

A disagreement is recorded and the proposed action has no effect. The conductor must revise the proposal before seeking a new agreement. During an engine run a valid `agree: false` at a required gate ends the run in escalation. Invalid replies may be retried. A hand conductor preserves each proposal and reply in sequence.

### 6.3 Advisory QA/QC findings

Findings from the optional final read go to the conductor and judge. `qa_fix` defaults to `false`. When it is `true`, the job requests at most one fix pass, limited to functions with real findings. Skip the fix if there is no valid report, no real finding, no builder, no scheduled accuracy reviewer or no run-wide round left.

An attempted fix costs one run-wide round. The builder receives the real findings as its work list. All accuracy slots scheduled for the fix's run-wide round review the candidate, including repeats and the accuracy member of an active double-check pair. The engine saves `reviews/qafix_<role>_<seat>.json`. The judge sees the scope, original version, candidate and reviews. It returns a distinct `qa_fix_acceptance` reply with boolean `accept`, `reasons` and, in the schema-shaped reply, `model`. The engine saves a valid reply in `verdicts/qafix_judge.json`. Acceptance requires every fix review to approve or raise only minor issues. Acceptance publishes the next version. Refusal keeps the pre-fix version. The engine records the outcome and obtains ordinary finish agreement without a second QC reading. A code-routed issue-up during the fix still stops the job.

### 6.4 Judge consultations

The conductor may consult the judge at any step. Record the step, question, answer, model and timestamp in `consultations/<n>.json` and account for the consultation in the audit.

### 6.5 Commander's intent: decide or issue up

Decide independently after critical thinking and due diligence when the matter is inside the user's stated intent and your delegated authority. Check the intent, authority and evidence first. Scale the work to the importance of the choice. For an important decision, visit the data at its source and run a practical test where feasible, including a Wizard-of-Oz test with a person simulating a step when appropriate. If a test is infeasible, record why. Memory can locate evidence. A tool-less seat names **what to check and where** for the conductor or a tool-enabled seat. Issue up when nobody can perform the needed check, or when authority, intent or material uncertainty still requires a decision above yours. An unnecessary issue-up and a missed issue-up are both defects.

Record every decision to proceed on a matter that could have been issued up, and every proposed issue-up, with the checks and their locations (§7). The seat proposes `route`. Code determines `code_route`, in this order.

| Condition | Code route |
|---|---|
| `authority` is `outside`, material uncertainty remains, no covering intent is stated, or no checks were supplied | `issue_up` |
| All checks are `memory` | `source_check` if a checker is available, otherwise `issue_up` |
| Importance is `high` and the record lacks a source, or a high-importance record lacks both a test and a reason it is infeasible | `source_check` if available, otherwise `issue_up` |
| Remaining case, inside authority with stated intent and sufficient evidence | `proceed` |

The gate uses the authority, intent text and checks in the record. The seat and judge remain responsible for their truth and relevance. A confirming checker must supply a located source and enough combined evidence for `proceed`. A negative check or exhausted invalid check issues up. **Follow the code route.** A proposed proceed routed directly to issue-up records `missed issue-up`. A proposed issue-up routed directly to proceed records `unnecessary issue-up` and work continues. An initial `source_check` does not receive either mismatch label, including after its final disposition.

`decisions.json` preserves the proposed and code routes, reason, evidence, defect and run position. `process.md` records the choice and what was checked where. `issue_ups.json` holds decisions escalated and operational blocks. An engine issue-up stops the job, writes `ESCALATION.md` and goes to the conductor, who decides within delegated authority or takes it to the user. The audit lists the decide-and-go's, issue-ups, defects and counts. Hand-conducted jobs use the same gate through the `decision` CLI and the conductor completes the audit.

The following severity thresholds are carried from the legacy manual. They guide the chief of staff in deciding what reaches the user. They are not configuration switches in engine 1.3.0.

| `escalation.level` (rank) | escalates on `blocker` | sev | fires | Decision under commander's intent |
|---|---|---|---|---|
| `commander` | `unachievable` — output can't be achieved as specified | 4 | immediately | The conductor takes the user the evidence and the choice to change the required output, relax a requirement or end the job. |
| `secretary` | `design_change` — plan doesn't work in reality, needs redesign | 3 | after ≥ `minIterationsForDesign` (default 3) iterations | The conductor can authorize a redesign within delegated authority that preserves the intended output. The user decides a change to the required outcome. |
| `chief_of_staff` | `scope_change` — needs a meaningful re-scope | 2 | when flagged | The conductor settles changes within delegated scope and brings the user a proposed change beyond it. |
| `general` | `unresolved` — agents + referee can't converge | 1 | at fix-loop exhaustion | The conductor settles the disagreement from evidence or commissions the missing check. The user receives the remaining decision if it requires their authority or material uncertainty persists. |

Thresholds are cumulative. A rank also catches each more severe blocker. Legacy `auto` caught none, and legacy `secretary` needed `maxFix >= 2` to reach three iterations at the default 3. A seat that reaches the boundary of its authority issues up immediately, including before a legacy iteration threshold. The rank named `chief_of_staff` is a severity threshold. The PM/conductor holds the office throughout the job.

### 6.6 Seat suitability at round ten

From **run-wide round 10** of one run onward, the judge may rule a listed seat unsuitable for its assigned role. The judge can name a configured primary or replacement. A ruling requires the exact seat alias, role, `unsuitable: true` and a nonempty reason. Before round ten a nonempty ruling list invalidates the verdict. Round ten with no ruling is an ordinary round. Several milestones can together reach ten even with a per-milestone cap below ten.

After a valid verdict with rulings, code saves the verdict, pauses each named alias, appends `seat_rulings.json` and one issue-up per ruling, and ends the run without another seat call. It processes rulings before verdict decisions. The user reassigns the affected seat in the preset or job input, or ends the job. A reassignment proceeds in a follow-on.

### 6.7 Follow-on runs

**The engine takes no outside input between rounds.** `user_channel` is loaded but supplies no input path. An issue-up or block ends the current run. After the conductor's decision and any assignment change by the user, start `python -m tikitaka run --config <job.json> --follow-on <earlier-run>` from `orchestrate/`.

Use a fresh directory separate from the unlocked predecessor. The engine reads the last artifact, latest milestone verdict's work list, decisions, issue-ups, suitability rulings and escalation reason. It writes `follow_on.json` naming the predecessor and includes the manifest and prior decisions in the new plan. The first builder gets the carried artifact and work list. With an artifact and an empty work list, it receives an instruction to revise only what the follow-on reason requires. An empty builder may install the snapshot as v1. The new run has its own counters, decision logs and agreements. QA runs if assigned in the new job.

For a ruled seat, the same role cannot use its former CLI, model and profile (script for a fake seat) as either primary or replacement. Changing only alias or effort does not count as reassignment. The engine checks the immediate predecessor's rulings. A preset trial taken over by hand stays hand-conducted. A later preset trial uses the then-current source.

## 7. Schemas and loop rules

`schemas.py` describes the vendor response shapes. With `structured_output: true` (default), Codex receives `--output-schema <file>` and Claude receives `--json-schema <json>` for reviews, verdicts, agreements, QA/QC, QA-fix acceptance and source checks. Claude's object-valued `structured_output` is read first. The builder returns text blocks. `gates.py` remains the authority on accepting a reply for the run, including evidence, role context, issue coverage, agreement and round eligibility. Turning off vendor shaping leaves these gates active.

**Review.** Return `role`, `seat`, `model`, `artifact_version`, `verdict` (`approve` or `revise`) and `issues`. Each issue has `id`, `location`, `problem`, `evidence`, `fix`, `severity` (`blocking`, `major`, `minor`) and boolean `fixable_in_loop`. Use `A-<seat>-<n>` for accuracy and `C-<seat>-<n>` for cold. An approval can have an empty list. Milestone and round are recorded by the engine in the path and process record.

**Judge verdict.** Return `artifact_version`, `plan_assessment`, `process_assessment`, `output_assessment`, `items`, `judge_items`, `improvements`, `improvement_necessary`, `seat_rulings` and `decisions`. Use empty arrays when appropriate. Each `items` entry identifies a reviewer issue, a decision, a reason and a nullable boolean `fixable_override`. `improve` calls for an edit. `keep` acknowledges the issue and retains the artifact. `reject` dismisses the finding, with its reason retained in the audit. Each judge-originated issue has `id` (`J-<n>`), `location`, `problem`, `fix`, `severity` and `fixable_in_loop`. A ruling has `seat`, `role`, `unsuitable: true` and a nonempty reason (§6.6). For compatibility, the verdict gate accepts omitted `judge_items`, `seat_rulings` and `decisions` as empty. The vendor shape requires the arrays.

**Decision record.** All twelve top-level fields below are required. The builder may append a JSON array inside `<<<DECISIONS` / `DECISIONS>>>` after `<<<CHANGES` / `CHANGES>>>`. The judge places the same objects in the verdict's `decisions` array. A hand conductor submits one object per `decision` command.

```json
{
  "id": "D-bld-1",
  "by": "builder",
  "matter": "Use the date printed on the signed specification.",
  "could_issue_up": true,
  "authority": "inside",
  "intent": "Use the signed specification as the reference.",
  "importance": "low",
  "material_uncertainty": false,
  "checks": [
    {"kind": "source", "what": "Checked the signature date", "where": "spec.md, Approval", "result": "The date is present."}
  ],
  "test_infeasible_reason": "",
  "route": "proceed",
  "reason": "The signed source settles the date."
}
```

Use `D-<seat>-<n>`, a nonempty author, matter and reason, boolean `could_issue_up` and `material_uncertainty`, `authority` of `inside` or `outside`, `importance` of `low` or `high`, and a requested `route` of `proceed` or `issue_up`. `intent` and `test_infeasible_reason` are strings which may be empty. Each check gives a `kind` of `source`, `test` or `memory` and nonempty `what`. Source and test need a nonempty `where`. The gate permits a missing location for memory and an optional text `result`. The vendor shape includes both fields. Only code supplies routing metadata. `could_issue_up` does not override the route. A malformed decision escalates directly.

**Review and verdict gates**

- Validate before use. Reject empty, truncated, incomplete, nonzero-exit or invalid structured replies. For an invalid review, retry twice after the first call. A configured replacement can then make up to three fresh attempts with the same inputs. Record the replacement. An incomplete required set escalates and never reaches the judge. Ordinary invalid verdicts are retried up to three total attempts. Without a valid verdict there is no next round.
- Review and judge issue IDs must be unique in a round. The judge must address every reviewer issue. A reviewer issue drives iteration only with `improve` and effective `fixable_in_loop: true`. A boolean fixability override needs a reason. An `improve` on an effectively unfixable issue fails the gate. A fixable judge-originated issue also drives iteration. Report unfixable issues separately.
- Each improvements entry starts with the driving IDs it resolves, for example `[A-bld-review-1, J-2] revise the opening requirement`. Every driving ID must be covered. An entry without IDs or naming a non-driving ID fails the gate. `improvement_necessary: "yes"` requires a driving item and a covering list. `"no"` requires none.
- No seat has a timeout by default. An explicit user cutoff or a reported harness stop is recorded with trigger and reason. An incomplete review is never accepted. Caps never kill a running seat. Code records tokens per call, role and round in `tokens.json`.

## 8. Auditability

The human audit should explain the plan, each role's contribution, findings, judge decisions and reasons including rejections, consultations, grants, cutoffs, replacements, incomplete review sets, rulings, decisions, issue-ups, QA assignment or result, and outcome. Give evidence paths and explain terms. Report decide-and-go and issue-up counts, including unnecessary issue-ups. The conductor also reports seat calls, tokens and minutes. The engine digest is taken before an optional auditor call. Use the final call record for job totals.

Code appends events to `process.md`, including calls, builder change-note paths, gate results, retries, replacements, cutoffs and decisions. When the final milestone leads directly to `finish` without QC, the process records one event with the text `no QC role configured (qa_qc is optional): QA/QC stage not run`. The fallback audit includes the same line, and the digest records `"qa": "not configured"`. The conductor may add a clearly separated narrative for deviations and their reasons. Preserve code-written events.

The usual directory is `_orchestrate/<job>_<timestamp>/`. Its records include:

- `plan.md`, `process.md`, `roles_resolved.json`, `overrides.json`, `double_check.json`, `tokens.json` and, on cutoff, `cutoffs.json`.
- `calls/` with prompts, argv without prompts, outputs and applicable schema, event and tool-seat logs.
- `artifacts/v<N>_<artifact_name>`, `artifacts/v<N>.changes.md`, `reviews/m<k>_r<r>_<role>_<seat>.json`, conditional `reviews/m<k>_r<r>_review_set.json`, `verdicts/m<k>_r<r>_judge.json`, bounded-fix reviews and `verdicts/qafix_judge.json`.
- `agreements/*.json`, `consultations/*.json`, extension outputs and, for a valid QC reading, `qa.json` and `qa_findings.json`. A completed fix build stages the candidate and change note in `qafix/`. Acceptance moves them into `artifacts/`.
- `decisions.json`, `issue_ups.json`, `seat_rulings.json`, `ESCALATION.md` on escalation, and `follow_on.json` on a successfully read follow-on.
- `audit_digest.json` and `AUDIT.md` on the engine's audit path. An invalid preset rejected by the CLI before engine startup has a block record and `ESCALATION.md` but no engine audit. The conductor accounts for that stop.

## 9. Consistency with shared instructions

`orchestrate/README.md` directs readers to this charter and the engine manual. The legacy launchers `orchestrate/Orchestrate.ps1` and `orchestrate/Orchestrate2.ps1` are retired stubs. Section 6.5 retains their escalation tiers and severity thresholds.

Hand-conduct until the preset trial passes. Use the engine seat adapter where supported; otherwise start each vendor CLI with a filtered environment and an explicit Codex sandbox. The engine's own filter removes variables whose names match its secret and provider patterns, unless a user override grants them for that role, and passes every other inherited variable; it is a name-based filter, not an allowlist (`orchestrate/tikitaka/README.md`, "Live-access rule for workers"). After a successful trial, run jobs with `orchestrate/tikitaka/`.

The coordination rules still apply: digests, delegation contracts, no recursive delegation and one writable owner. Assign work by context boundary. Cold review, accuracy review and judgment require different inputs.

## 10. Required tests

Use scripted seats for deterministic routing and gate tests. Preserve observed output for live checks. A required check closes with a recorded pass on the relevant revision or the user's named amendment.

1. Exercise double-check for N run-wide rounds across milestones, session scope and project scope. Verify isolation across projects and non-project sessions, persistence across sessions of one project, precedence of an explicit disable, missing active pair and rejection of an agent-written job block.
2. Inspect actual worker environments, including a worker filled by the conductor's agent. Verify credential filtering, profile selection, user-only override provenance, rejection of job-config grants, project/session isolation and `project-complete` clearing.
3. Refuse missing, skipped or latest-disagreed plan, milestone and finish gates and an agreement without an orchestrator proposal. Verify one final advisory QC reading with real and cosmetic findings, retry of invalid reports, and ordinary finish when all attempts fail. Check the optional single fix, its real-only scope, the complete scheduled accuracy set, judge acceptance or refusal, final version, round cost and absence of a second QC reading. Exercise a fix-builder issue-up and verify the recorded interruption. Check QC evidence in both assigned and fallback audits.
4. Reject invalid and cut-off reviews, retry and replace under the attempt limits, and withhold an incomplete set from the judge. Reject duplicate seat aliases and issue IDs, inconsistent verdicts, non-fixable improvements, improvements with missing or non-driving IDs, uncovered driving IDs and empty improvements with `"yes"`.
5. Exercise a long-running reviewer with no default cutoff, an explicit cutoff with its log and incomplete output, and cap checks between rounds. Dispatch a declared extension at a supported stage and check its actual inputs and output.
6. Route an evidenced, low-impact, in-authority choice to `proceed` and find the checks and locations in the audit. Route an outside-authority choice to `issue_up` and verify work stops at the conductor. Exercise material uncertainty, missing intent, high importance with a source and test or an infeasibility reason, and both mismatch defects. A gate that misses or unnecessarily requests an issue-up fails its test.
7. Send a memory-only record from a tool-less seat through a recorded source check. Verify confirmation with located evidence, failure to confirm, and issue-up with no checker. Exercise the hand-conducted `decision` command, its log and its distinct return codes.
8. Read fixture presets with an isolated settings root, including both tables, and exercise the presets-folder override. Recognize exactly the five filenames and report other `.txt` names. Test discovered profiles, agent aliases, display names, direct names, normalized and malformed efforts, comments, blank lines, partly filled entries and unresolvable assignments. Verify line diagnostics, no seat launch on a rejected preset, and no test or run writing the live preset folder. Exercise the phase-shaped team with repeated accuracy slots and `ultracode`.
9. Exercise an empty cold slot with accuracy assigned, an empty primary accuracy slot with another reviewer assigned, an omitted line, and repeated accuracy and cold slots. Check `not_run`, fresh independent reviews and delivery of **every** valid required review. Exercise empty researcher, pair, auditor and orchestrator. Verify persisted pre-dispatch blocks for no reviewer, missing judge and missing builder without an artifact. Verify that a direct job without QC and presets with an empty or absent QC line reach finish directly after the last milestone, with the process and audit records of §8. With a supplied artifact, verify v1 and a later revision block when a builder is needed. Verify that a requested QC fix can be skipped for lack of a builder, a scheduled accuracy reviewer or a remaining round. Check both round limits, the ordinary finish on the last available round and the cap reason when a later milestone's rounds are withheld.
10. Exercise the selected Claude review route, its read-only tool allowlist and refusal of disallowed tools. Inspect actual argv, turns, reported models, validated reply and judge delivery. For an ultracode reviewer, run `tests/tikitaka/test_ultracode_live.py`. Verify the seed read and CLI refusals of `Write`, `Edit`, `Bash`, `PowerShell`, `NotebookEdit`, `WebFetch` and `WebSearch` separately for the `Agent` sub-agent and the completed `Workflow` step. Verify that the CLI refuses each child's own calls to these tools; do not attribute the refusals to a particular mechanism. Retain the session tool list or record its absence. Compare each child's assistant responses with the assigned model in the parent's seat-log usage. Check the Agent stream and the unchanged folder on both persistence settings. Read the step transcript only with persistence on and check workflow delivery with persistence off. Exercise the shipped schema-shaped review through the seat adapter and verify the final task-notification origin. Retain `ultracode unconfirmed` until there is separate evidence of the requested invocation. Probe both vendor schema flags with valid content and demonstrate the code validators rejecting broken content. Check a fresh Windows Codex seat's recorded `mxc` and `-s read-only` arguments.
11. Refuse a suitability ruling at run-wide round nine. Accept a valid ruling at ten, exercise ten without a ruling, and verify validation of seat, role and reason, persisted rulings, pause, issue-up and absence of subsequent seat calls.
12. Exercise the no-between-round-input branch. End a blocked run, then start a fresh follow-on after the conductor's decision. Verify predecessor preservation, artifact, work list, decisions, rulings, reason and changed assignment. Refuse an overlapping destination or reuse of the ruled assignment. A preset-1 real run on current source is a separate acceptance check after the user saves their team.
