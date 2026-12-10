# tasknames

Named tasks for Claude Code. Write a task once as a file, then call it by name in any prompt:

```
please ::daily_note() before lunch
```

Claude receives the task file's exact instructions as hidden context, and you see one dim receipt line per task (name, revision, the first 8 characters of the file's sha256, `chars=` the length in characters of the generated entry, and the file's path). The text you typed is not changed. A call the mod cannot honour stops the prompt with a reason. For a prompt typed in the local prompt box (`composer`), the mod also tries to put your draft back in the box; this is best effort, and a prompt from any other origin is not put back.

Calling `::name()` sends the task body and the task file's absolute path (the entry's last line, `path: ...`) to Claude.

Version 0.1 expands tasks without arguments: `::name` and `::name()`.

## Install

At the prompt of a terminal session:

```
/plugin install tasknames --marketplace hchoi41/agentsetup
```

At the minimum version the mod declares (2.1.341) this installs at user scope at once, with no prompt. Run `/task where` afterwards: it prints the library folder the mod reads and the path of the Node runner. The mod never replaces another command. If another command already holds `/task`, the mod registers `/tn` instead. If both are held, it registers neither and shows a dim notice; `::name` calls still work.

From a copied folder instead (the folder that holds `.claude-plugin/marketplace.json`):

```
/plugin install tasknames --marketplace <path to the copied folder>
```

From a shell, put a path that holds spaces in double quotes:

```
claude plugin install tasknames --marketplace "<local path>"
```

Install one copy only. If a machine has the folder copy (`tasknames@tasknames-local`) and you move to the GitHub marketplace, uninstall the local copy first: two installed copies both expand every call.

The library folder must be an absolute local path, by the rules of the system Claude Code runs on, after expansion. `~` means `HOME` on Linux, WSL and macOS and `USERPROFILE` on Windows; `%USERPROFILE%` always means `USERPROFILE`. On Windows the library must be on a local drive (`C:/tasklib`, `C:\tasklib`). A UNC path (`//server/share/tasklib`) is refused, because the file API Claude Code gives mods refuses it. `/tasklib` and `C:tasklib` are drive-relative and are also refused. On Linux, WSL and macOS it is a path that starts with `/`; `C:/tasklib` is relative there and refused. A relative path is refused, so a project folder cannot supply tasks. If Claude Code does not report the system, every library path is refused.

## A task file

One flat folder (default `~/tasklib`), one file per task, named `<name>.task.md`:

```markdown
---
format: 1
name: daily_note
rev: 1
summary: Write today's note from the open items of the current project.
---
## Goal
Write a short note for today that lists the open items.
## Steps
1. Read the open items.
2. Group them by topic.
## Done when
Every open item appears once.
## Output
A bullet list.
```

Frontmatter is a small fixed subset (`format`, `name`, `rev`, `summary`, `shadows`, `aliases`, `params`), read by a hand-written parser. Names are ASCII: `^[a-z][a-z0-9_]{0,40}(\.[a-z][a-z0-9_]{0,40}){0,2}$`.

Version 0.1 refuses, with "update tasknames", a call with arguments, a task with parameters, a body that holds `{{arg:`, a body that calls another task, a non-empty `aliases`, and any `format` other than 1.

## Calls in a prompt

- `::name` counts at the start of a line, after whitespace, or after an opening bracket or quote; never inside fenced or inline code. A backslash-escaped backtick (`\``) starts no inline code. Indentation is measured in Markdown columns, a tab moving to the next stop of 4, from where a blockquote's content starts (after `>` and its optional space). A fence counts inside a blockquote (`> ~~~`), inside a list item (`- ` or `1. ` items, at any indent) and in both nested; a fence opened in a blockquote ends where the blockquote ends. `std::vector` and `a::b` are left alone.
- Write `\::name` to send a call as plain text.
- An unknown name written as a call (`::x(` or `::x()`) always stops the prompt, with a "did you mean" suggestion when a known task name is near and without one otherwise.
- An unknown bare name (`::x`) passes through with a dim note, unless a known task name is near: then the prompt stops with "did you mean". Near means at most one edit away for an unknown name shorter than 6 characters, and at most two edits away for one of 6 characters or more (an edit adds, removes or changes one character).
- Only prompts you type (`composer`) or send through Remote Control (`bridge`) are expanded. Add more origins with the `extraOrigins` option (for example `sdk`).
- Limits: all new task entries of one prompt at most 20,000 characters; existing context plus new entries at most 200,000. Over a limit, the prompt stops; nothing is truncated.
- While `<library folder>/.git` shows a merge or rebase under way, or a task file holds conflict markers, calls are refused. The merge check looks only at `<library folder>/.git`, so keep the library at the top of its own repository (the runner's `push-checked` requires that too).

## The /task command

| Command | What it does |
| --- | --- |
| `/task list` | Lists the tasks with revision and summary |
| `/task show <name>` | Prints a task file with its path and sha256 |
| `/task where` | Prints the library folder and the runner path |
| `/task lint` | Checks every task file, including a secret scan |
| `/task expand "<text>"` | Dry run: prints the exact entries and the expand hash |

All of them only read. Their output is for you alone: it is shown in the transcript and sent in no request to Claude (`isTextDisplayOnly`), so `show` and `expand` do not hand Claude task bodies or paths. Calling a task with `::name()` in a prompt does send them (see the top of this file).

## Same instructions on every machine

Each entry carries the task file's sha256, computed over the file's text as UTF-8 after a leading byte order mark (BOM) is removed and every CRLF or CR line end is turned into LF. So a file saved with a BOM or with Windows line ends hashes the same as its LF twin. The expand hash is sha256 over the entries in order, each without its final `path:` line and followed by one NUL byte, so two machines at the same library revision get the same hash whatever their folder names are. Compare it with:

```
node runner/runner.ts expand <library folder> "::daily_note()"
```

The runner needs Node 22.18 or newer on the 22.x line, or Node 23.6 or newer (they run `.ts` files directly). It lives in the plugin folder (see `/task where`).

## Keeping the library in git

Keep the library in a private repository of its own, with `*.task.md text eol=lf` in `.gitattributes`. Push only through the runner. It first refuses unless the library folder (`--repo`, or the working folder) is the top of its own repository, so a library kept in a subfolder of another repository cannot push that repository's history. It then fetches the branch from the destination, refuses unless the remote branch is an ancestor of `HEAD`, scans every outgoing commit for secrets, and pushes exactly the scanned commit with a lease. It reads the bytes of every file an outgoing commit adds or changes: a UTF-16 file (with or without a byte order mark, as Windows PowerShell 5.1 `>` writes) is scanned by its decoded text if it decodes cleanly and holds no control characters other than tab, CR and LF. A binary file, a UTF-32 file, or one in an encoding it cannot decode stops the push with the file's name. If the push itself times out or the connection breaks, it reports "outcome unknown; check the remote" instead of "nothing pushed". It pushes no tags (`--no-follow-tags`) and no submodule commits (`--recurse-submodules=no`), whatever `push.followTags` and `push.recurseSubmodules` say. It ignores `GIT_DIR`, `GIT_WORK_TREE` and the other variables that point Git at another repository, and it turns off replacement objects (`GIT_NO_REPLACE_OBJECTS=1`), so what it scans is what it pushes. A configured remote must have exactly one push URL; that URL is used for both the fetch and the push. A remote with several push URLs is refused:

```
node runner/runner.ts lint <library folder>
node runner/runner.ts push-checked <remote URL> <branch> --repo <library folder>
```

## Options

| Option | Default | Meaning |
| --- | --- | --- |
| `libraryPath` | `~/tasklib` | Library folder, an absolute local path; `~` (`HOME` on Linux, WSL and macOS, `USERPROFILE` on Windows) and `%USERPROFILE%` are expanded |
| `extraOrigins` | empty | Prompt origins expanded besides `composer` and `bridge` |
| `libraryRemote` | empty | Reserved for library sync in a later version |
| `syncEnabled` | `false` | Reserved for library sync in a later version |

## Tests

```
claude plugin validate .
claude plugin test .
node --test "runner/*.test.mjs"
```

## Licence

MIT. See `LICENSE`.
