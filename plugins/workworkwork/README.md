# workworkwork

Skills for managing one-time projects and recurring operations. Choose the skill that matches what should happen to the work.

| Skill | What it does |
|---|---|
| `projectify` | Turns a recurring operation into a project with a deadline and acceptance criteria, moves its folder, removes it from the operations dashboard, and updates the project index. |
| `project-complete` | Signs off a finished project, moves its deliverables to `30.OUTPUT/`, and triggers wiki knowledge extraction from the project's inputs and working record. |
| `start-project` | Creates the folders for a new project with a firm deadline, registers it, checks for earlier artifacts and recipes, and starts its working record. |
| `operationalize` | Turns a project into a recurring operation, makes its recipe the standing procedure, sets the cadence and runner, and gives it an ON/OFF switch on the dashboard. |
| `recycler` | Frees disk space in a project or operation folder by removing output a harness wrote and can write again (temp, run, score, render folders, caches, exact copies), on a list the user approves first. A folder is proposed only when a run log or brief beside it names it and a same-version brief or recipe exists; it is kept if anything inside cannot be read, if it holds a link, or if a searched file outside it points into it. Approved regenerable output is deleted; other residue is held 30 days. On a finished project it also drafts lessons with their source. |

Helpers: `start-project`, `projectify` and `operationalize` run `scripts/check_folder_policy.py` and `scripts/build_address_index.py`, which need Python 3.12 or later; `build_address_index.py` also needs the package `openpyxl` (use a Python environment that has it, or `python -m pip install openpyxl`).

## Calling a skill

`start-project`, `projectify`, `operationalize`, `project-complete`, and `recycler` change project or operation state and run only when called by name. On Claude Code they carry `disable-model-invocation: true`. On Codex their `agents/openai.yaml` carries `allow_implicit_invocation: false`.

## Install

```text
/plugin marketplace add hchoi41/agentsetup
/plugin install workworkwork@agentsetup
```

## License

MIT.
