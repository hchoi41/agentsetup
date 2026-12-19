"""Parsing copied from query-trail hooks/gate.py sha256 ceb5d8b249be53beaf5ce1063e9bbfeb6ffdff31efea217281fe342fd176f597 (query-trail unchanged).

Warn about visible agent launches that could inherit session credentials.
codex_sandbox.py also uses this plugin-local parser and event reader.
"""

import json
import re
import shlex
import sys


VENDOR_CLIS = {"codex", "copilot", "aider", "gemini", "claude"}
POWERSHELLS = {"pwsh", "powershell"}
SHELLS = POWERSHELLS | {"bash", "sh", "zsh", "dash", "cmd"}
SEGMENT_OPS = {";", "&&", "||", "|", "&", "|&", "\n"}
REDIRECTS = {">", ">>", ">|", "&>", "&>>", ">&"}
PREFIX_WORDS = {"sudo", "command", "exec", "nohup", "time", "xargs"}
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
EXECUTABLE_SUFFIX = re.compile(r"(?i)\.(exe|cmd|bat|ps1)$")
PYTHON = re.compile(r"python(?:\d+(?:\.\d+)*)?|py")


def segments(cmd: str, posix: bool = True) -> list[tuple[list[str], list[str]]]:
    """Return the words and redirection targets of each visible shell segment."""
    lex = shlex.shlex(cmd, posix=posix, punctuation_chars=";&|<>\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    # A tokenization error goes to the fail-open handler at the entry point.
    toks = list(lex)
    out = []
    words = []
    targets = []
    i = 0
    while i < len(toks):
        t = toks[i]
        if t in SEGMENT_OPS or ("\n" in t and not t.strip(";&|\n")):
            out.append((words, targets))
            words, targets = [], []
        elif t in REDIRECTS or (t.endswith(">") and t.rstrip(">").isdigit()):
            nxt = toks[i + 1] if i + 1 < len(toks) else ""
            if t == ">&" and nxt.isdigit():
                i += 1
            elif nxt and nxt not in SEGMENT_OPS:
                targets.append(nxt)
                i += 1
        elif t in ("<", "<<", "<<<"):
            i += 1
        elif t.isdigit() and i + 1 < len(toks) and toks[i + 1] in REDIRECTS:
            pass  # File descriptor before a redirection.
        else:
            # Non-POSIX shlex retains outer quotes and Windows path separators.
            if not posix and len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'":
                t = t[1:-1]
            words.append(t)
        i += 1
    out.append((words, targets))
    return [(w, r) for w, r in out if w or r]


def _command(words: list[str]) -> tuple[str, list[str], bool]:
    """Find the executable and its argv, tracking env -i in its prefix."""
    i = 0
    empty_env = False
    while i < len(words):
        word = words[i]
        i += 1
        if ASSIGNMENT.match(word):
            continue
        base = word.replace("\\", "/").rsplit("/", 1)[-1]
        name = EXECUTABLE_SUFFIX.sub("", base).lower()
        if name in PREFIX_WORDS:
            continue
        if name != "env":
            return name, words[i:], empty_env

        while i < len(words):
            option = words[i]
            if option == "-i":
                empty_env = True
            elif option in ("-u", "--unset", "-C", "--chdir"):
                i += 2
                continue
            elif option == "--":
                i += 1
                break
            elif not option.startswith(("--unset=", "--chdir=")):
                break
            i += 1
    return "", [], empty_env


def _vendor_in(cmd: str, shell: str, depth: int = 0, inherited_scrub: bool = False):
    """Yield (CLI, arguments, scrub detected) in command order."""
    local_scrub = False
    for words, _ in segments(cmd, posix=shell not in POWERSHELLS | {"cmd"}):
        name, args, empty_env = _command(words)
        if shell in POWERSHELLS and name in {"enter-agentenv", "exit-agentenv"}:
            local_scrub = name == "enter-agentenv"
            continue
        scrubbed = inherited_scrub or local_scrub or empty_env

        # Hub engines and conductors own their child launches. A vendor name
        # in their argv is data. The scrub wrapper can also expose a literal
        # child argv after "--", which the independent sandbox check can use.
        wrapper = name == "spawn_scrubbed.py"
        if PYTHON.fullmatch(name) and args:
            script = args[0].replace("\\", "/").lower().split("/")
            wrapper = script[-2:] == ["scripts", "spawn_scrubbed.py"]
        if wrapper:
            if "--" not in args:
                continue
            name, args, _ = _command(args[args.index("--") + 1:])
            scrubbed = True

        if name in {"npx", "pnpx", "bunx"}:
            i = 0
            while i < len(args) and args[i] in {"--", "-y", "--yes", "--no-install"}:
                i += 1
            name, args, _ = _command(args[i:])
        if name == "gh" and args[:1] == ["copilot"]:
            name, args = "copilot", args[1:]

        if name in VENDOR_CLIS:
            yield name, args, scrubbed
        elif name in SHELLS and depth < 3:
            for i, flag in enumerate(args[:-1]):
                if flag.lower() in {"-c", "-lc", "/c", "-command"}:
                    if name in POWERSHELLS or name == "cmd":
                        inner = " ".join(args[i + 1:])
                    else:
                        inner = args[i + 1]
                    yield from _vendor_in(inner, name, depth + 1, scrubbed)
                    break


def _setup_query(name: str, args: list[str]) -> bool:
    queries = (["--version"], ["-V"], ["--help"], ["-h"])
    if args in queries or args[:2] in (["login", "status"], ["auth", "status"]):
        return True
    if name == "claude" and args[:2] in (["plugin", "validate"], ["plugin", "list"]):
        return True
    return name == "codex" and args[:1] in (["exec"], ["e"]) and args[1:] in queries


def scrub_warning(launches):
    for name, args, scrubbed in launches:
        if scrubbed or _setup_query(name, args):
            continue
        if name == "claude":
            options = args[:args.index("--")] if "--" in args else args
            if not any(arg.partition("=")[0] in {"-p", "--print"} for arg in options):
                continue
        return (
            f"Warning from agent-setup. The {name} launch has no visible environment "
            "scrub and could inherit session credentials. Use the hub conductor, "
            "scripts/spawn_scrubbed.py, Enter-AgentEnv in PowerShell, or env -i."
        )
    return None


def read_payload() -> dict:
    """Read UTF-8 event bytes as in query-trail hooks/_hooklib.py."""
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    try:
        data = json.loads(raw) if raw.strip() else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def run_hook(check) -> None:
    event = read_payload()
    tool = event.get("tool_name")
    if event.get("hook_event_name") != "PreToolUse" or tool not in ("Bash", "PowerShell"):
        return
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict):
        return
    cmd = tool_input.get("command")
    if not isinstance(cmd, str) or not cmd.strip():
        return
    warning = check(_vendor_in(cmd, tool.lower()))
    if warning:
        print(json.dumps({
            "systemMessage": warning,
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "additionalContext": warning,
            },
        }), flush=True)


# Windows and Bash both pass the event on stdin. Keep stdout for the host response.
if __name__ == "__main__":
    try:
        run_hook(scrub_warning)
    except Exception:
        # Warning-only hooks fail open. An internal error produces no decision or warning.
        pass
