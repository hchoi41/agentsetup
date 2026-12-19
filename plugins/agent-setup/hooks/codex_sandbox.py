"""Parsing copied from query-trail hooks/gate.py sha256 ceb5d8b249be53beaf5ce1063e9bbfeb6ffdff31efea217281fe342fd176f597 (query-trail unchanged).

Warn when a visible codex exec or codex e launch needs a sandbox choice.
"""

# These options consume a separate argument unless written as --option=value.
# Their values can themselves be words such as "exec" or look like flags.
VALUE_OPTIONS = {
    "-a", "--ask-for-approval", "-c", "--config", "-C", "--cd",
    "-i", "--image", "-m", "--model", "-o", "--output-last-message",
    "-p", "--profile", "--add-dir", "--color", "--disable", "--enable",
    "--local-provider", "--output-schema",
}
BYPASS = {"--dangerously-bypass-approvals-and-sandbox", "--yolo"}
SAFE_MODES = {"read-only", "workspace-write"}


def _sandbox_issue(args: list[str]) -> str | None:
    saw_exec = False
    unrestricted = False
    mode = None
    i = 0
    while i < len(args):
        word = args[i]
        i += 1
        if word == "--":
            break
        flag, equals, value = word.partition("=")
        if flag in {"-s", "--sandbox"}:
            if not equals and i < len(args) and not args[i].startswith("-"):
                value = args[i]
                i += 1
            mode = value
            unrestricted |= mode == "danger-full-access"
        elif word.startswith("-s") and not word.startswith("--"):
            mode = word[2:]
            unrestricted |= mode == "danger-full-access"
        elif word in BYPASS:
            unrestricted = True
        elif word in {"-h", "--help", "-V", "--version"}:
            return None
        elif flag in VALUE_OPTIONS:
            if not equals:
                i += 1
        elif not word.startswith("-") and not saw_exec:
            if word not in {"exec", "e"}:
                return None
            saw_exec = True

    if saw_exec and unrestricted:
        return "full"
    if saw_exec and mode not in SAFE_MODES:
        return "missing"
    return None


def sandbox_warning(launches):
    needs_sandbox = False
    for name, args, _ in launches:
        if name != "codex":
            continue
        issue = _sandbox_issue(args)
        if issue == "full":
            return (
                "Warning from agent-setup. This Codex command requests unrestricted "
                "execution, and full access needs the user's approval."
            )
        if issue == "missing":
            needs_sandbox = True
    if needs_sandbox:
        return (
            "Warning from agent-setup. codex exec needs an explicit sandbox. "
            "Use -s read-only or --sandbox workspace-write."
        )
    return None


# Windows and Bash run this check in isolated Python. Import the parser from this package.
if __name__ == "__main__":
    try:
        import os
        import sys

        # Isolated mode omits the script directory. Load this plugin's own copy.
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from scrub_launch import run_hook

        run_hook(sandbox_warning)
    except Exception:
        # Warning-only hooks fail open, including if the local parser cannot load.
        pass
