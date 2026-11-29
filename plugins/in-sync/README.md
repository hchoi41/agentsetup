# in-sync

Skills for keeping project files, session context, and the understanding of a task in sync.

| Skill | What it does |
|---|---|
| `cloud-sync` | Publishes a project's or operation's full `10.INPUT/` and `30.OUTPUT/` to OneDrive, along with `20.PROCESS/` metadata and a recipe checked against the outputs. |
| `session-handoff` | Carries work across chats or devices through two phases, wrapping up the current session and restoring its context in the next one. |
| `session-resume` | Restores the previous session's context, tasks, and briefing, including when work continues on another device. |
| `session-wrap-up` | Prepares the current session for continuation in a fresh chat on the same computer or another device. |
| `brain-sync` | Repeats back the user's focus, recalls named tasks and variables, and shows which context owns each task and what evidence supports the claim. |

## Calling a skill

`cloud-sync` changes synced state and runs only when called by name. On Claude Code it carries `disable-model-invocation: true`. On Codex its `agents/openai.yaml` carries `allow_implicit_invocation: false`.

`brain-sync` can also start when you say “repeat back,” when either side spots a leap in logic, or before work starts on an unclear task.

## Brain-sync reports

Choose draw.io or HTML. HTML is the default. Both rendering skills are optional and come from the `visual-animal` plugin.

| Available skills | How the report is written |
|---|---|
| Both | `drawio-drill-updown` writes draw.io. `learn-visual-animal` writes HTML. |
| One | The installed skill writes its format. The report names the missing skill. |
| Neither | `brain-sync` writes a plain HTML page with the same fields, quotes the stated focus, shows the steps up to the claim, and names both missing skills. |

An active project or operation is the folder the session is working in that contains `10.INPUT/`, `20.PROCESS/`, and `30.OUTPUT/`. Report locations depend on that context.

| Where you are working | New report | Task and variable names |
|---|---|---|
| Active project or operation | `20.PROCESS/{YYYYMMDD}_{project}_brain_sync_report_v{N}.html` or `.drawio` | `20.PROCESS/{YYYYMMDD}_{project}_brain_sync_names_v{N}.md` |
| Outside a project or operation, with a hub `workspaces/` folder | `workspaces/{YYYYMMDD}_brain_sync_report_v{N}.html` or `.drawio` | Session-only |
| Outside both | `{YYYYMMDD}_brain_sync_report_v{N}.html` or `.drawio` in the current working folder, as stated in the report | Session-only |

Each report gets a fresh version. Calling `brain-sync` by name uses the same report destination unless you specify one. The report shows where it was written and where its names can be recalled.

## Install

```text
/plugin marketplace add hchoi41/agentsetup
/plugin install in-sync@agentsetup
```

## License

MIT.
