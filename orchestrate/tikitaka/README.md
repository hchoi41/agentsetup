# tikitaka

Tikitaka 1.2.0 builds and reviews a text artifact against its specification. A job JSON supplies the work. The user can select a local role preset or supply the team in the job. The engine runs the seats, validates their replies and writes a run directory containing the artifact, evidence, decisions and audit.

## Authority and tests

The role charter governs roles, access, gates and the loop. The packaged charter path is `docs/tikitaka_role_charter.md`. This manual describes the 1.2.0 implementation.

| Module | Responsibility |
|---|---|
| `config.py`, `presets.py`, `role_names.py`, `profiles.py` | Job input, team resolution and profiles (§2) |
| `selection.py`, `access.py`, `preflight.py`, `seats.py` | Installer CLI selection, double-check, worker access and actual launch arguments (§§3.6, 5) |
| `engine.py`, `gates.py`, `schemas.py` | Loop, decisions, vendor shapes and acceptance gates (§§4, 6, 7) |
| `follow_on.py`, `runlog.py` | Predecessor checks and the run record (§§6.7, 8) |

The engine uses the Python standard library. Run `python -m pytest tests/tikitaka` from the hub or scratch root for the test suite. The `fake` seat adapter runs local Python scripts for deterministic tests. To include the installer guard integration tests, put `pwsh` on `PATH` and set `TIKITAKA_TEST_SELECTION_GUARD` to the real `Assert-AgentCliSelection.ps1`. The tests copy that file into temporary installations with their own selection records.

## Running a job

Run from `orchestrate/`. Brackets in the synopsis mark optional arguments.

```text
python -m tikitaka run --config job.json [--config-from-user] [--project SLUG] [--session ID]
                       [--override role=ENV1,ENV2] [--hub PATH] [--run-dir PATH]
                       [--follow-on EARLIER_RUN] [--preflight-only]
python -m tikitaka decision --run RUN_DIR --record DECISION.json [--can-check]
python -m tikitaka profiles [list] [--no-status]
python -m tikitaka profiles create --cli claude|codex --name NAME
python -m tikitaka profiles login  --cli claude|codex --name NAME
python -m tikitaka clear-project-overrides SLUG
```

| `run` flag | Meaning |
|---|---|
| `--config PATH` | Required job JSON. `spec`, `sources`, `artifact` and role `read_dirs` resolve relative to the config file. |
| `--config-from-user` | Use only for a config written or passed by the user. Enables consideration of its `double_check` block. Preset selection needs no such flag. |
| `--project SLUG` | Replaces the config's `project` and selects project settings. |
| `--session ID` | Selects session settings when the job has no project. |
| `--override role=ENV1,ENV2` | User-typed grant of named environment variables to one role. Repeat for other grants. |
| `--hub PATH` | Hub root, by default the directory containing `orchestrate/`. |
| `--run-dir PATH` | Output directory. Default `<hub>/_orchestrate/<job name>_<YYYYmmdd_HHMMSS>`. Use a new directory for each job. |
| `--follow-on EARLIER_RUN` | Read an unlocked predecessor and start a separate job with the current config. A default follow-on directory gets a numeric suffix if needed to avoid an existing directory. |
| `--preflight-only` | Load the job, run its normal preflight checks and write the run records. Success prints `preflight_ok` and exits 0. The engine writes the audit itself and stops before seat dispatch. |

An ordinary completed invocation prints `<status>: <run directory>`. A runner holds an exclusive `run.lock` containing its PID and removes it on normal exit. A second runner cannot acquire it. Stale locks require manual inspection. Check that the recorded process has ended before removing its lock.

### Saved agent CLI selection

The public installer records the user's selected CLIs in `00.ABOUT/AGENT_CLI_SETUP.json`. Before checking logins or calling any seat, `run` invokes `scripts/Assert-AgentCliSelection.ps1` from the installation root, the directory containing `orchestrate/`. This applies to ordinary, follow-on and preflight-only jobs. `--hub` supplies the hub argument independently of where the guard is installed.

```text
pwsh -NoProfile -NonInteractive -Command "& '<guard>' -InstallationRoot '<installation-root>' -HubRoot '<hub>' -RequiredClis @('claude','codex')"
```

The engine passes a PowerShell array containing each assigned `claude` or `codex` CLI once, sorted by name, including configured replacements. A job using only Codex passes `@('codex')`. A job using neither passes `@()`. Path literals double embedded single quotes. On a nonzero exit the runner prints the guard's output, records `preflight_failed` and exits 1 before contacting a provider. A directory at the guard path or an error starting the guard also stops the job. When the guard is missing, the runner checks the installation root, the hub and the ancestors of both for saved state. Finding state requires repairing the installation. With neither guard nor state, the job proceeds. `process.md` records the guard path and result or that no guard is installed.

### Agent profiles

A profile is a CLI configuration folder on this machine. The engine uses the installed profiles.

| CLI | Folders under the user's home | Profile names | Variable given to seat |
|---|---|---|---|
| `claude` | `.claude`, `.claude-<x>` | `claude`, `claude-<x>` | `CLAUDE_CONFIG_DIR` |
| `codex` | `.codex`, `.codex-<x>` | `codex`, `codex-<x>` | `CODEX_HOME` |

Claude discovery looks for `.claude.json`, `.credentials.json`, `settings.json` or `projects`. Codex discovery looks for `auth.json` or `config.toml`. A folder pointed to by the corresponding environment variable is also discovered if it contains a marker. `profiles` lists names, paths and the CLI's own login status. `--no-status` skips the status calls.

Each directly assigned Claude or Codex role names a discovered profile or its path. Presets can resolve the profile through the user's agent table. The profile pass checks the assigned roles and runs `claude auth status --json` or `codex login status`. Nested reviewer replacements are outside this profile pass.

- In a terminal the CLI reports missing profiles or logins and can offer to create a profile or log in, with the user's agreement. `profiles create` creates the folder and runs `claude auth login` or `codex login`. It refuses an existing profile. A name is the CLI name or a `<cli>-<name>` matching the lowercase naming rules. Declining the offered fix stops the run.
- Without a terminal the command reports a needed config correction or prints the applicable create/login commands and exits 3. The engine records the profile block in the run directory. It uses the CLI's login commands without reading credential contents.

### Presets

Only the user writes live presets. The reader opens the selected preset and its optional lookup tables for reading. Agents can show template text. The defaults are:

```text
~/.maxagent/tikitaka/
  agents.txt
  models.txt
  presets/
    preset-1.txt
    preset-2.txt
    preset-3.txt
    preset-4.txt
    preset-5.txt
```

Set `"preset": "preset-1"` using the stem, without `.txt` or a path. Only those five exact filenames are recognized. Other `.txt` filenames are ignored and listed in the successful preset report. There is no role-count limit. The test-only directory settings are `TIKITAKA_SETTINGS_ROOT` for the entire settings tree, including both tables, and `TIKITAKA_PRESETS_DIR` for the presets directory alone. `TIKITAKA_PROFILE_HOME` can isolate profile discovery in fixtures. Keep fixture tables and presets out of live settings.

A preset is UTF-8 text, optionally with a BOM. Each nonblank line before its first `#` has four pipe-separated fields. Surrounding whitespace is trimmed.

```text
# Example fragments. The display names and aliases need matching local table entries.
accuracy_reviewer | reader | Review Model | medium
accuracy_reviewer | reader | Review Model | ultracode
cold_reviewer | | |
researcher | | |
```

The second accuracy slot above is `accuracy_reviewer_n2`. A complete preset also needs the assignments described under **Empty roles**. A full assignment supplies agent, model and effort together. An omitted known role or three empty assignment fields leave that role empty. The report's `empty` includes both cases. `skipped` identifies explicitly empty lines. An empty line for a named extension still requires its stage declaration in the job. A blank separator creates no slot.

| Input | How it resolves |
|---|---|
| `agent` | A discovered `claude`, `codex` or correspondingly prefixed profile name takes precedence. Otherwise the engine looks up the exact, case-sensitive alias in `<settings root>/agents.txt`. Each row is `agent \| cli \| profile`. For `fake`, the third field is the test script path, relative to the settings root unless absolute. |
| `model` | A display name in `<settings root>/models.txt` resolves by case-insensitive name and matching CLI. Rows are `display name \| cli \| value`. Otherwise a direct vendor value must match `[a-z0-9][a-z0-9._:-]*`. This is a syntax check. Actual model support is determined by the vendor. Mapped values pass through. A `fake` seat keeps its supplied model text. |
| `effort` | Lowercase the input, map `extra high` and `x-high` to `xhigh`, then accept an ordinary `[a-z]+` value. Vendor support is checked at launch. In a preset `ultracode` selects the Claude tool route with no `--effort` flag. It rejects on other CLIs. |
| `role` | A built-in or a job-declared extension. Primary accuracy and cold roles and declared extensions can repeat. The ordinal counts all lines for the base role, even an empty first slot. Later names use `_n2`, `_n3`, etc. Other built-ins reject a repeat. A generated slot must have a distinct name. |

Both optional tables accept `claude`, `codex` and `fake` rows, comments and blank lines. Conflicting entries for one key reject the table. Direct profile names and direct CLI model values can be used without tables. To resolve a team written with aliases and display names, the user supplies the real tables as well as the preset.

The shipped [role template](role-preset-template.txt), [example agent table](agents.example.txt) and [example model table](models.example.txt) are reference files. The template lists all built-ins, repeats and a `style_checker` extension example. Keep that line only for a job with its stage declared. The real files live in the user's settings root.

Preset assignment takes precedence over job `seat`, `cli`, `model`, `effort`, `profile`, `script` and `ultracode` for the assigned slot. Role-specific metadata such as `tools`, `read_dirs`, `replacement` and `instruction` may come from the job. Configure a repeated built-in's metadata under its resolved name, for example `accuracy_reviewer_n2`. Repeated extensions inherit their base declaration and may have slot-specific metadata. Preset aliases are generated from agent and slot, sanitized and made unique. `roles_resolved.json` shows what the engine actually used.

A partly filled line, unknown agent, malformed effort, unresolved display name or invalid extension declaration rejects the preset before seat launch. Line errors report file, line number and original text. Invalid selection or an absent file reports the name or path. The CLI records `blocked: invalid preset: …`, writes `ESCALATION.md` and `issue_ups.json` in a safe run directory, and exits 3. A mapped profile that is absent or logged out is handled by the later profile check.

**Preset trial pass criterion.** A real job must reach `finished` under `preset-1`. Its run directory must record the resolved roles, delivery of all three validated accuracy reviews and the validated cold review to the judge, the invocation of any tool-enabled review seat, the verdict, the audit and the judge's agreements.

## Job config

### Example config with an example roles block

This is an **example** of direct assignment. Replace the angle-bracket model placeholders with actual job-supplied CLI values and select profiles present on the machine. The cloud login check illustrates an optional dependency. Most jobs omit it.

<!-- example-model-ids: begin -->
```json
{
  "name": "tikitaka_readme",
  "spec": "spec.md",
  "sources": ["../tikitaka/config.py", "../tikitaka/engine.py"],
  "brief": "Write the engine README from its specification and implementation.",
  "intent": "Give the next conductor a manual they can use to run and inspect a job.",
  "artifact_name": "README.md",
  "planned_functions": ["Explains how to run a job", "Lists the run directory files"],
  "milestones": [],
  "max_iterations": 2,
  "token_cap": null,
  "structured_output": true,
  "project": "my-project",
  "user_channel": true,
  "require_logins": ["cloud"],
  "login_commands": {"cloud": ["gcloud", "auth", "print-access-token", "--quiet"]},
  "roles": {
    "orchestrator": {"seat": "engine", "cli": "internal"},
    "builder": {"seat": "bld", "cli": "claude", "profile": "claude", "model": "<builder-model>", "effort": "high"},
    "accuracy_reviewer": {
      "seat": "rev1", "cli": "codex", "profile": "codex", "model": "<accuracy-model>", "effort": "ultra", "sandbox": "read-only",
      "replacement": {"seat": "alt-acc", "cli": "claude", "profile": "claude", "model": "<replacement-model>", "effort": "high"}
    },
    "cold_reviewer": {"seat": "rev2", "cli": "claude", "profile": "claude-b", "model": "<cold-model>", "effort": "high"},
    "judge": {"seat": "rev2-judge", "cli": "claude", "profile": "claude-b", "model": "<judge-model>", "effort": "high"},
    "qa_qc": {"seat": "rev1-qa", "cli": "codex", "profile": "codex", "model": "<qc-model>", "effort": "ultra"},
    "auditor": {"seat": "rev2-audit", "cli": "claude", "profile": "claude-b", "model": "<audit-model>", "effort": "medium"},
    "style_checker": {
      "seat": "sty", "cli": "claude", "profile": "claude", "model": "<style-model>", "effort": "medium",
      "stage": "build", "receives": ["plan"], "hands_off_to": "builder",
      "instruction": "List the style rules that apply to this artifact."
    }
  }
}
```
<!-- example-model-ids: end -->

With a preset containing the needed assignments, a small job can instead be written as:

```json
{
  "name": "review_draft",
  "preset": "preset-1",
  "spec": "spec.md",
  "artifact": "draft.md",
  "brief": "Check the supplied draft against the specification.",
  "planned_functions": ["Explains the procedure in the specification"],
  "roles": {
    "source_checker": {"tools": ["Read", "Grep"], "read_dirs": ["evidence"]}
  }
}
```

Here `artifact` can supply the first version if the builder is empty. The illustrated `tools` metadata applies if the preset assigns a compatible source checker.

### Top-level keys

| Key | Default | Meaning |
|---|---|---|
| `name` | Config stem | Name in plan, audit and default run directory. |
| `spec` | Required | UTF-8 specification file for the builder, reviewers and judge. |
| `sources` | `[]` | UTF-8 files sent to the builder, accuracy reviewers, judge and an invoked source checker. Excluded from the cold prompt. |
| `brief` | `""` | Task description for the plan, researcher and `before_plan` extensions. |
| `intent` | `brief` | Text stating the outcome and delegated purpose. Used in builder and judge decision prompts. |
| `preset` | Absent | Select a recognized team by stem. Without it the direct roles rules apply. |
| `roles` | Required without `preset` | Direct assignments, or job-specific metadata and extension declarations when a preset supplies the team. |
| `artifact` | Absent | Path to an existing UTF-8 artifact. An empty builder may install it as v1. In a normal run with a builder the first build starts from the brief. A carried follow-on snapshot takes precedence when available. |
| `artifact_name` | `"artifact.md"` | Filename portion of `artifacts/v<N>_<artifact_name>`. |
| `planned_functions` | `[]` | Ordered functions for an assigned QA seat, labeled `Q1`, `Q2`, etc. A pass needs evidence quoted from the artifact. |
| `milestones` | `[]` | One loop per entry. An empty list runs one loop, `m1`. |
| `max_iterations` | `3` | Maximum rounds per milestone loop, from 1 to 12. This setting places no cap on the run-wide total across milestones. |
| `token_cap` | `null` | Total-token threshold checked at the start of each milestone round. Active rounds and later gates, QA, fix and audit may exceed the threshold. |
| `structured_output` | `true` | Boolean. Requests vendor schemas on supported structured calls. The engine validators run with either value. |
| `double_check` | `{"enabled": false}` | Optional reviewer pair. A job-config value needs `--config-from-user`. |
| `project` | `null` | Slug for project settings. `--project` replaces it. |
| `user_channel` | `true` | Loaded into the job. The engine has no between-round user-input channel. |
| `require_logins` | `[]` | Names of extra authenticated commands the job needs checked before seat dispatch. |
| `login_commands` | `{}` | Map each required name to an argv list that exits 0 on success. There are no built-in extra logins. An undefined name rejects the config. |

A top-level `overrides` in a job JSON is rejected as a grant and logged in `overrides.json` and `process.md`. `--config-from-user` controls the provenance of `double_check` only.

### Roles block

Direct jobs require entries for `orchestrator`, `builder`, `accuracy_reviewer`, `cold_reviewer`, `judge` and `auditor`. Optional built-ins are `qa_qc`, `researcher`, `source_checker`, repeated reviewers `accuracy_reviewer_n<k>` and `cold_reviewer_n<k>` (`k ≥ 2`), and the separately activated `accuracy_reviewer_2` / `cold_reviewer_2` pair. The orchestrator is internal coordination even if assigned an external CLI.

| Role key | Behavior |
|---|---|
| `seat` | Required in direct entries. Unique alias across assigned roles. One agent can hold several roles under distinct aliases. |
| `cli` | Required in direct entries. Only `claude` and `codex` run vendor seats. `fake` runs local test scripts. `internal` provides engine coordination and the fallback audit. The parser accepts `copilot` for old configs. Copilot cannot run a job. |
| `model`, `effort` | The preset or job must supply a model and effort for every vendor seat, including replacements. There is no default effort. A missing assignment records an issue-up before profile checks or seat calls. The adapter passes `--model` and `--effort` to Claude, `-m` and `model_reasoning_effort` to Codex. The Claude `ultracode` route deliberately leaves ordinary effort empty and omits `--effort`. |
| `profile` | Discovered Claude/Codex profile name or folder path. The adapter uses the resolved profile folder for the seat. |
| `sandbox` | Codex, default `read-only`. Reviewers, judge, QA, auditor and source checker must use `read-only`. Windows refuses `workspace-write` and adds `-c windows.sandbox="mxc"`. Checked as the call is built. |
| `cutoff_seconds` | Explicit seat timeout. There is no default timeout. |
| `replacement` | Alternate reviewer assignment object with `seat`, `cli`, model, effort and relevant role options. Used after three failed primary attempts on that review. The replacement gets three attempts and the same role's access grants. A replacement does not become the permanent primary for later rounds. |
| `tools`, `read_dirs`, `ultracode` | Read-only review/source-check route described below. Also validated for configured replacements. |
| `setting_sources` | Claude `--setting-sources` value, empty by default. |
| `script` | Python script for `fake`. A direct role's script is resolved from the launch directory. A preset's fake agent table resolves it against the settings root. |
| `stage` | Required on extensions. Accepts `before_plan`, `build`, `review`, `verdict`, `after_loop`, `final`. The loop dispatches extensions at `before_plan`, `build` and `review` only. Built-in dispatch is fixed. |
| `receives`, `hands_off_to`, `instruction` | `instruction` goes in the extension prompt. `receives` is stored. Stage selects the actual input (brief, plan or artifact). `hands_off_to` labels the recorded output. Before-plan output joins the plan's research, build output is sent to the builder, and review-stage extension output is recorded only. |

### Empty roles

These behaviors apply to preset jobs. A known role omitted from the file is empty even if the job supplies metadata for it.

| Empty assignment | Result |
|---|---|
| Orchestrator | Internal coordination (`engine`). |
| Researcher or extension | Skip it. An extension explicitly named in the preset still needs its job declaration. |
| Builder | Use the supplied or carried UTF-8 artifact as v1. Block with `blocked: builder not assigned` if there is no readable artifact, or later if another build is needed. |
| Accuracy or cold slot, including repeats | Skip it. In a dispatched round log `not run` and list it in `not_run`. All remaining assigned reviewers run. |
| All primary and repeated reviewer slots | `blocked: no reviewer assigned`. The `_2` pair does not meet this prerequisite. When both `_2` seats are assigned, the message names the missing primary lines and explains that the double-check pair runs only alongside primary reviewers. |
| Double-check pair | Skip while inactive. If active, either missing member escalates at review dispatch. |
| Judge | `blocked: judge not assigned`. |
| QA/QC | An empty or omitted `qa_qc` line takes the run directly from the last milestone agreement to `finish`. |
| Auditor | Internal recorded-event fallback audit (`engine-audit`). |
| Source checker | No automatic check is available. A decision that requires one issues up. |

Assignment checks validate vendor models and efforts, then test judge, builder/artifact and primary review availability in that order. An initial assignment block is persisted before any seat call. Empty slots by themselves are valid preset syntax.

### Claude tool seats and source checking

Only built-in accuracy/cold reviewer slots, the `_2` pair and `source_checker` can use the Claude tool route. Tests can use `fake`. `tools` accepts only the exact names `Read`, `Glob` and `Grep`. Any other tool raises `PreflightError` before dispatch. `read_dirs` is a list of nonempty directory path strings, resolved against the config directory and passed to Claude as `--add-dir`. Nonempty `read_dirs` requires a tool route. These arguments grant CLI context and restrict tool names. They do not establish an OS read boundary. Give a cold seat access only to its permitted material.

`ultracode: true`, or the Claude preset effort `ultracode`, adds the `ultracode` prompt prefix, omits `--effort` and defaults to `Read`, `Glob` and `Grep`. The seat conducts the review directly. An explicit `tools` list replaces the default. The adapter sends the selected tools in both `--tools` and `--allowedTools`, keeps `--strict-mcp-config`, and uses the configured `setting_sources`. Ordinary Claude seats default to empty tools and setting sources. For a tool call, read `.seatlog.json` for actual reported turns and model usage. `process.md` labels this route `ultracode unconfirmed`. A correct review still goes through its gate to the judge.

A Claude `source_checker` needs at least one allowed tool to count as available. A Codex checker uses its native read-only sandbox without the Claude `tools` keys. A fake checker supplies test observations. Source checks are dispatched on a decision route, outside the scheduled reviewer set.

## What a run does

1. **Preflight.** Check the saved agent CLI selection, then record the resolved assignments. For a follow-on, read the predecessor and check reassignment. Check for assignment blocks, collect user grants, reject job-config grants, validate tool routes, check assigned profiles, resolve Claude/Codex executables as applications and run required login commands. `--preflight-only` ends here and writes the digest and engine-generated audit.
2. **Research and plan.** An assigned researcher and `before_plan` extensions receive the brief. The engine writes `plan.md` from the brief, functions, milestones, roles and research. The judge must agree at `plan_approval`.
3. **Build and review.** Build extensions receive the plan. The builder returns the complete artifact and change note, optionally followed by decisions. An empty builder can supply the first version as described above. The engine routes builder decisions before dispatching reviewers. Assigned accuracy and cold reviewers run in parallel, plus the active optional pair. Each cold prompt contains the spec and current artifact as task evidence. Only a full validated set with unique issue IDs reaches the judge. Review-stage extensions run separately.
4. **Verdict and milestone.** The judge assesses plan, process, output and reviews, decides every finding and lists concrete edits by driving item ID. A nonempty `seat_rulings` list takes effect first. Otherwise the engine routes the verdict's `decisions`. `improvement_necessary: "no"` leaves the loop. `"yes"` starts a revision from the work list unless capped. `stopped_by_cap` is set when the token threshold stops a round or the last permitted round still calls for improvement. A preset or follow-on job reaching its token cap before its first review with no version yet escalates. Each milestone requires its own `milestone_m<k>` agreement.
5. **QA/QC (optional).** When assigned, QA returns one pass or fail per planned function. A pass needs a nonempty verbatim passage of the final artifact, compared after whitespace normalization. On failure the judge must agree to `qa_failure_handling` before one bounded fix. The builder changes failed functions only. All assigned accuracy reviewers review it, including the active `_2` accuracy member. Without an accuracy reviewer the fix escalates. The judge can accept only if every fix review approves or raises only minor issues. On acceptance QA runs once more. A refused fix or second failure escalates. When configured, QC is still a gate in 1.2.0; an advisory mode is not built yet.
6. **Finish and audit.** Every completed artifact run requires a separate `finish` agreement. With QC assigned, the judge receives the final artifact and passing QA result. Without QC, the judge receives the final artifact and the same notice recorded once in `process.md` and in the fallback audit: `no QC role configured (qa_qc is optional): QA/QC stage not run`. The engine writes `audit_digest.json` and `AUDIT.md` on its final audit path, including handled escalations and preflight failures inside `Engine.run`. Several CLI-level refusals occur before this path.

Reviews, ordinary verdicts, agreements, QC, fix-acceptance replies and source checks have at most three attempts each. A reviewer with a configured replacement can make three primary attempts plus three replacement attempts. A valid disagreement is a decision. The engine stores it and stops at the required gate. A malformed builder or verdict decision record also escalates directly.

### Schema-shaped replies

With `structured_output: true`, supported calls request a shape from `schemas.py`. Codex gets `--output-schema <absolute .schema.json path>`. Claude gets the compact schema itself via `--json-schema`. This applies to review, verdict, agreement, QA, QA-fix acceptance and source-check replies. Builder, researcher, consultation, extension and audit replies use their text protocols.

For a Claude JSON envelope the reader first takes an object-valued `structured_output`, then a string `result`. A fake seat uses the same reader. Codex reads the final message from its output file. `gates.py` still extracts and validates the structured reply in context. A correctly shaped verdict can fail for uncovered issues and a correctly shaped QA pass can fail for missing quoted evidence. `structured_output: false` disables the vendor flags and preserves validation.

### Decisions and the `decision` CLI

A seat decides within delegated authority after checking the stated intent and evidence. An important decision needs a located source and a practical test or a reason the test is infeasible. A tool-less seat uses memory to name the source check for someone who can do it. Missing a necessary issue-up and raising an unnecessary one are both defects.

A builder appends an optional JSON array in a `<<<DECISIONS` / `DECISIONS>>>` block after its `<<<CHANGES` / `CHANGES>>>` block. A judge uses the verdict's `decisions` array. For hand conduction, put **one object** in the input file. All fields shown below are required at the decision level.

```json
{
  "id": "D-reader-1",
  "by": "accuracy_reviewer",
  "matter": "Use the approved definition from the specification.",
  "could_issue_up": true,
  "authority": "inside",
  "intent": "Apply the approved definition.",
  "importance": "low",
  "material_uncertainty": false,
  "checks": [
    {"kind": "source", "what": "Read the approved definition", "where": "spec.md, Definitions", "result": "The definition is explicit."}
  ],
  "test_infeasible_reason": "",
  "route": "proceed",
  "reason": "The source settles the choice."
}
```

`id` uses `D-<seat>-<n>`. `authority` is `inside` or `outside`, `importance` is `low` or `high`, and the requested `route` is `proceed` or `issue_up`. Both flags are booleans. Text is required for `by`, `matter` and `reason`. `intent` and `test_infeasible_reason` may be empty. `checks` is an array of objects with `kind` (`source`, `test`, `memory`) and nonempty `what`. A source or test needs nonempty `where`. Memory may omit its location. The gate accepts an optional text `result`. Vendor-shaped checks include `where` and `result`.

Code routes outside authority, material uncertainty, empty intent or no checks directly to `issue_up`. Memory alone, or insufficient evidence for a high-importance decision, routes to `source_check` if a checker is available, otherwise `issue_up`. Remaining evidenced choices proceed. `could_issue_up` is recorded and does not change the result. A checker returns matching `id`, boolean `confirmed`, `checks` and `reason`. Confirmation requires a located source and sufficient combined evidence. Failure to confirm or to produce a valid check issues up.

The record contains the original `route`, the effective `code_route`, `why` and `defect`. A direct `proceed` → `issue_up` mismatch is `missed issue-up`. A direct `issue_up` → `proceed` mismatch is `unnecessary issue-up`. The engine follows the code route. For an initial `source_check` it retains `initial_code_route` and the valid check, records the final disposition and does not recalculate the mismatch label. A final issue-up stops the job for the PM/conductor, who decides or brings the matter to the user.

```text
python -m tikitaka decision --run path/to/hand-run --record path/to/decision.json --can-check
```

The hand command locks the run directory, validates one record, appends `decisions.json` and `process.md`, and appends `issue_ups.json` on `issue_up`. It prints the route, defect and reason. `--can-check` tells the router the hand conductor has a checker. It does not launch one.

| `decision` exit | Conductor action |
|---|---|
| `0` | Proceed on the recorded evidence. |
| `2` | Correct the unreadable or invalid decision record. |
| `3` | Stop the job and settle the issue or take it to the user. |
| `4` | Obtain the named source check and submit the evidenced disposition. |

The hand conductor handles the stop or source-check handoff and includes the records in the hand audit. This command does not write `ESCALATION.md`, regenerate an audit or change a running job.

### Seat suitability and follow-on runs

At **run-wide round 10 or later**, a judge may return:

```json
"seat_rulings": [
  {"seat": "rev1", "role": "accuracy_reviewer", "unsuitable": true, "reason": "The same source was misread after correction."}
]
```

Use `[]` for no ruling. A ruling before ten, an unknown seat/role combination, a flag other than `true` or an empty reason invalidates the verdict. The run-wide count spans milestones. On an accepted ruling the engine saves the verdict, records each ruling and issue-up, pauses the named seats and makes no more seat calls. The user reassigns or ends the job.

**Can the engine take outside input between rounds? No.** `user_channel` has no operating branch. A blocked or escalated engine job has ended. To act on the conductor's decision, amended assignment or new evidence, start a follow-on with the current job input.

```text
python -m tikitaka run --config amended-job.json --follow-on path/to/earlier-run --run-dir path/to/new-run
```

The destination must be fresh and separate, including no ancestor/descendant overlap. The predecessor must be unlocked and have `audit_digest.json` or `ESCALATION.md`. It need not have escalated. The reader takes the highest numbered artifact, checks its version against the digest when present, and reads the latest numerically ordered milestone verdict's improvements, with the digest verdict as fallback. QA-fix acceptance is not a work list.

`follow_on.json` identifies the predecessor, status and reason, artifact path/version, work list, issue-ups, rulings and decision count. The actual prior decisions are included in the new `plan.md`. The first builder gets the carried artifact and work list. If an artifact has no work list, the instruction limits revisions to the follow-on reason. Without a builder, the carried UTF-8 snapshot can be installed as v1 with its original newlines. A prior block before any artifact can also be followed once assignments are sufficient. The new run starts its own version and round counts and obtains fresh agreements.

A ruled seat's old `(cli, model, profile path or profile)` identity is refused for the same role in either the new primary or replacement assignment. For `fake` the script identifies the target. Changing alias or effort alone has no effect on this check. It reads the immediate predecessor's `seat_rulings.json` and resolved roles. The predecessor is opened for reading only.

## User overrides and double-check settings

The settings root defaults to `~/.maxagent/tikitaka`. Session and project JSON files are outside the hub and run directories.

| Source | Scope |
|---|---|
| `--override role=ENV1,ENV2` | This run. Logged with the session ID. |
| `<settings root>/projects/<slug>.json` | Runs for that project until completion. |
| `<settings root>/sessions/<id>.json` | Runs using that session ID with no project, while the setting is present. |

For example, a user-owned settings file may contain:

```json
{
  "overrides": [{"roles": ["builder"], "access": ["GH_TOKEN"], "reason": "User-authorized branch work"}],
  "double_check": {"enabled": true}
}
```

Grant only variables the role needs. The engine selects active grants at preflight and applies that selection when constructing each worker environment. The run's `overrides.json` records accepted grants with scope and source, and rejected job-config entries. A relayed prompt or run-directory record cannot supply a grant.

`python -m tikitaka clear-project-overrides SLUG` removes `overrides` and `double_check` from the project settings, sets `"completed": true`, prints `cleared overrides for project SLUG` and exits 0. The hub's project-complete procedure calls it. For access grants the engine also recognizes a completed display name in `00.ABOUT/PROJECT_INDEX.md` through `00.ABOUT/PROJECT_REGISTRY.json`. The double-check lookup uses the settings-file completion test only.

### Double-check

Double-check adds `accuracy_reviewer_2` and `cold_reviewer_2` to the ordinary review set. The bounded fix uses its accuracy member. Both assignments must exist when double-check is active. The engine picks the first applicable setting:

1. `double_check` in an uncompleted project's settings file.
2. `double_check` in a non-project job's session settings file.
3. A user-supplied job-config block under `--config-from-user`.

An explicit project/session `{"enabled": false}` overrides an enabled job block. These settings use `enabled` only. Their `duration` and `start_round` are ignored. For the job block use:

```json
"double_check": {"enabled": true, "duration": {"type": "iterations", "n": 2}, "start_round": 1}
```

Type must be `iterations` and `n` positive. Include `duration` when enabled. If omitted, config validation can pass and review dispatch raises an uncaught `KeyError`. `start_round` defaults to 1. The inclusive interval ends at `start_round + n - 1`, counting across milestones. The engine consults double-check settings at review dispatch and overwrites `double_check.json` with the latest state. This settings lookup does not provide a channel for new work, evidence or assignments between rounds.

## Run directory

| Path | Contents and timing |
|---|---|
| `run.lock` | Runner PID while the lock is held. A crash can leave a stale lock. |
| `plan.md`, `process.md` | Plan and code-appended timestamped events, including the CLI selection guard result, calls, gates, retries, decisions, skips, replacements, cutoffs and escalations when they occur. |
| `roles_resolved.json` | Resolved primary assignments and configured replacements, model/effort, profile or script, tool settings and source. `preset_report` includes line rows, empty and explicitly skipped slots, and ignored filenames. Internal fallback entries are marked. |
| `overrides.json`, `double_check.json` | Accepted/rejected grants and the latest double-check state. |
| `tokens.json`, `cutoffs.json` | Tokens and available usage per call with role, seat, milestone and round. Cutoffs carry trigger and reason. `cutoffs.json` is written on first cutoff. |
| `calls/<tag>_<seat>.*` | Raw call files described below. |
| `artifacts/v<N>_<artifact_name>`, `artifacts/v<N>.changes.md` | Artifact versions and separate change notes, including the origin of a supplied v1. |
| `reviews/m<k>_r<r>_<role>_<seat>.json` | Individual validated reviews. Fix reviews also have `reviews/qafix_<role>_<seat>.json`. |
| `reviews/m<k>_r<r>_review_set.json` | Written for preset rounds and rounds with repeated reviewers. `ran` lists scheduled reviewers, `not_run` the empty primary/repeated slots. A valid review file for each required slot and the verdict establish delivery. The set file can exist before an incomplete-set stop. |
| `verdicts/m<k>_r<r>_judge.json`, `verdicts/qafix_judge.json` | Validated milestone verdicts and separate bounded-fix acceptance. |
| `agreements/<key>_seq<N>.json` | `plan_approval`, `milestone_m<k>`, `qa_failure_handling` on a QA failure, and `finish`. Each stores the proposal and the judge's answer. |
| `consultations/<n>.json`, `extensions/<stage>_<role>.json` | Judge consultations and extension outputs. The extension filename is reused when the same stage/role runs again. |
| `qa.json`, `qa_rerun.json` | When QA runs, the first QA result and any validated bounded-fix rerun. A passing rerun also replaces `qa.json`. On a failing rerun `qa.json` retains the original. |
| `decisions.json`, `issue_ups.json`, `seat_rulings.json` | Decision records with routes/checks/defects, escalations including operational blocks, and validated suitability rulings. Initialized as lists by `RunLog`. |
| `follow_on.json` | Predecessor and carried-state manifest after a successful predecessor read. |
| `ESCALATION.md` | Failure, reference to attempts and decision needed on an engine issue-up or CLI preset block. |
| `audit_digest.json` | Status, final version, cap state, verdicts, rejected and unfixable items, replacements, cutoffs, tokens, process, file list, decisions, issue-ups, rulings and counts. Includes `"qa": "not configured"` when the job has no QC role. Compiled before the optional auditor call. |
| `AUDIT.md` | Human audit from the auditor or the engine fallback from recorded events. A stop can suppress the auditor seat. |

Most call paths use `Path.with_suffix`. For a dotted alias such as `rev2.judge`, the last dotted part is replaced, so the output ends in `_rev2.md` and the argv record in `_rev2.argv.json`. Use undotted aliases to retain the full alias in these paths. The tool-seat log appends its suffix to the full base instead.

| Call suffix | Contents |
|---|---|
| `.prompt.md`, `.argv.json` | Prompt and actual argv saved separately before subprocess launch after argv checks. The prompt goes on stdin. For a fake structured call the invocation record is an object with `argv` and schema title. |
| `.schema.json` | Schema file passed to Codex on a shaped call. Claude carries the JSON inline in argv. |
| `.md`, `.stdout.txt`, `.err` | Final text, raw stdout and stderr after a completed process. |
| `.events.jsonl` | Codex stdout event stream used for token accounting. |
| `.seatlog.json` | Tool-route argv, integer `num_turns` if available, model names with reported `outputTokens`, overall output tokens, and optional origin kind and total cost. Missing metrics remain empty or null. Written even on a tool-call timeout once the launch try/finally has been entered. |

On a user timeout the prompt and argv have already been written. A Codex schema file can also exist. The regular post-process output and event files are not guaranteed. Codex may have written its own final-message file.

## Statuses and exit codes

| `run` result | Exit | Meaning |
|---|---|---|
| `preflight_ok` | `0` | `--preflight-only` completed the setup checks. The run directory contains the resolved roles, process record, digest and engine-generated audit. |
| `finished` | `0` | The judge agreed at all required gates, and QA passed if configured. The last adopted artifact is the deliverable. |
| `escalated` | `3` | The job needs a conductor decision. Examples include an assignment block, code-routed issue-up, unsuitable seat, incomplete review set, missing agreement, invalid verdict after retries, incomplete build or failed bounded fix. Inspect `issue_ups.json`, `ESCALATION.md` and `process.md` when present. |
| `preflight_failed` | `1` | An engine setup/launch check failed. A CLI selection failure stops all seat calls, including the auditor. Other examples include an extra login check, CLI resolution, disallowed tool or sandbox, or argv longer than 8,000 characters. Some checks run at seat invocation, after artifacts may exist. A failed auditor launch can instead leave the prior status and produce a fallback audit. |

An ordinary invalid config, such as a missing mandatory direct role, missing `spec` or duplicate direct role alias, raises an uncaught error before engine startup (traceback, exit 1). An existing run lock also raises an uncaught preflight error. A rejected **preset** has its own CLI block-and-record path with exit 3 and no engine audit. An unsafe follow-on destination can return 3 before an engine audit or escalation file can be written. A bad predecessor detected inside engine preflight is recorded in the fresh destination.

## Cut-off prevention rule

Calls have no timeout by default. An authorized `cutoff_seconds` marks that call incomplete, logs `user request` and never admits a partial review. Claude gets `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0`. If stderr reports the harness stopping background tasks, the engine records `situation (runner)`.

Cutoffs are logged in `process.md` and `cutoffs.json`, including replacement reviewers. An incomplete builder artifact escalates. Structured reply handling rejects incomplete or nonzero-exit reviews, verdicts, agreements, QA results, bounded-fix acceptances and source checks. A cutoff uses one of the applicable attempts. Free-text roles such as researcher, extension, consultation and auditor do not have this structured-reply gate.

## Live-access rule for workers

Each launched seat gets a fresh subprocess, a temporary working directory and its prompt on stdin. The environment filter removes, case-insensitively:

- Names containing `TOKEN`, `SECRET`, `KEY`, `PASSWORD`, `OAUTH` or `CREDENTIAL`.
- Names beginning `CLAUDE_CODE_`, `CLAUDECODE`, `ANTHROPIC_`, `GOOGLE_`, `GCLOUD`, `CLOUDSDK_`, `OPENAI_`, `GH_`, `GITHUB_`, `AZURE_`, `AWS_` or `GWS`.
- `CLAUDE_CONFIG_DIR` and `CODEX_HOME`.

Other variable names pass through. A user grant can pass a named filtered variable to a named role. After filtering, the adapter sets the resolved profile variable when supplied and always sets Claude's background-wait variable. A replacement uses its role's grants. The assigned-role profile check does not automatically resolve the nested replacement's `profile` into the adapter's `_profile_path`.

Claude uses `--no-session-persistence`, `--strict-mcp-config`, explicit tool selection and empty setting sources unless configured otherwise. Codex uses `--ignore-user-config` and an explicit sandbox. The 8,000-character argv guard includes executable, flags, model, effort, output paths, directories and any inline schema. Prompt length does not count.
