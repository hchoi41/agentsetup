# agent-setup

Skills for keeping the shared agent setup and the tools on a machine up to date.

| Skill | What it does |
|---|---|
| `agentsetup-sync` | Publishes the local setup to GitHub, installs the latest setup on a machine, or brings changes made in the repository back into the local setup. |
| `setup-agents` | Asks which optional agent CLIs you want, then sets up your selection, including the choice to opt out of multi-agent execution. |

## Calling a skill

`agentsetup-sync` and `setup-agents` change setup state and run only when called by name. On Claude Code they carry `disable-model-invocation: true`. On Codex their `agents/openai.yaml` carries `allow_implicit_invocation: false`.

## Hooks

The plugin carries two warning-only hooks, the launch scrub check and the explicit Codex sandbox check. They take effect only when you install or enable the plugin. They never block the action that triggered them. On Windows, Codex uses the bundled `run_windows.cmd` launcher. It checks for Python 3.10+ on PATH as `python.exe` or `py.exe -3` before forwarding the event. The Bash commands remain available for Claude Code. Review any changed hook commands in your host before trusting the new version.

## Install

```text
/plugin marketplace add hchoi41/agentsetup
/plugin install agent-setup@agentsetup
```

## License

MIT.
