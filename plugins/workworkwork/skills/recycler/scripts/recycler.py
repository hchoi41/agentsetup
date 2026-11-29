"""Inspect, approve and recycle output in a single project or operation."""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from fnmatch import fnmatchcase
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import unicodedata
from uuid import uuid4

if os.name == "nt":
    import msvcrt
else:
    import fcntl


ENGINE_VERSION = "1.0.0"
PROCESS = "20.PROCESS"
HISTORY = "13.memory_hdd"
LOCK = ".recycler.lock"
ALLOWED_ROOT = ContextVar("recycler_allowed_root", default=None)
CHUNK = 1024 * 1024
LIMIT = 5_000_000
PATTERNS = ["temp*", "tmp*", "run", "runs", "*_runs", "cache", "*_cache",
            ".cache", "__pycache__", ".pytest_cache", "render*", "renders",
            "scores", "score_*"]
EXCLUDES = ["template*", "templates"]
TRANSCRIPTS = ["*run_log*", "*last_message*", "*.log", "*stdout*", "*stderr*"]
BRIEFS = ["brief*"]
PROTECTED = ["*_recycler_list_v*", "*_recycler_lessons_v*", "*_recycler_hold_v*",
             "*.recycler-approval.json", "*.recycler-outcome.json", "lesson*", "template*"]
ARTIFACTS = PROTECTED[:5] + ["*_recycler_report_v*", LOCK, ".recycler-write-*"]
EXTENSIONS = set(".md .txt .json .jsonl .csv .yaml .yml .html .htm .py .ps1 .toml .ini .xml".split())
VERSION = re.compile(r"(?i)(?<![0-9a-z])v(\d+)(?![0-9])")
TAGS = {0xA000000C, 0xA0000003}
SCOPE = ("searched: this target's 20.PROCESS, 10.INPUT and 30.OUTPUT text files under "
         "5 MB; not searched: anything outside this target, and the files listed under "
         "'not searched'")
HOLD_TERM = ("Held on the same disk: frees no space until final disposal. At expiry "
             "nothing happens by itself; disposal needs the user's approval.")


class Refusal(ValueError):
    pass


class OutsideAllowedRoot(Exception):
    """Abort the whole command, including inside per-item error handlers."""


def require(condition, reason):
    if not condition:
        raise Refusal(reason)


def allowed_path(path):
    """Check the resolved location but retain the spelling for the no-link checks."""
    root = ALLOWED_ROOT.get()
    if root is not None:
        resolved = Path(os.path.realpath(path))
        if not resolved.is_relative_to(root):
            raise OutsideAllowedRoot(f"outside RECYCLER_ALLOWED_ROOT: {path}")
    return path


def matches(name, patterns):
    return any(fnmatchcase(name.casefold(), pat.casefold()) for pat in patterns)


def now():
    return datetime.now().astimezone()


def stamp():
    return now().strftime("%Y%m%d")


def canonical(obj):
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_text(obj):
    return json.dumps(obj, ensure_ascii=True, indent=2, allow_nan=False) + "\n"


def audit():
    name = os.environ.get("RECYCLER_AUDIT_LOG")
    if not name:
        return
    log = checked(Path(name))
    stream = open(log, "a", encoding="utf-8", buffering=1)
    events = {"open", "os.listdir", "os.scandir", "os.remove", "os.rmdir", "os.mkdir",
              "os.rename", "os.replace", "shutil.move", "shutil.rmtree"}

    def record(event, args):
        if event not in events:
            return
        count = 2 if event in {"os.rename", "os.replace", "shutil.move"} else 1
        for value in args[:count]:
            if isinstance(value, (str, bytes, os.PathLike)):
                path = os.path.abspath(os.fsdecode(value))
                stream.write(f"{event}\t{path}\n")
                if event == "open" and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT |
                                                  os.O_TRUNC | os.O_APPEND):
                    stream.write(f"open.write\t{path}\n")

    sys.addaudithook(record)


def lexical(path):
    path = Path(path)
    for part in path.parts:
        require(part.casefold() != HISTORY, "13.MEMORY_HDD path")
        require(part != "..", "parent traversal in path")
        if os.name == "nt" and part != path.anchor:
            require(not re.search(r'[:*?"<>|\x00-\x1f]|[ .]$|~\d+(?:\.|$)', part)
                    and not re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", part),
                    "ambiguous Windows path")
    if os.name == "nt":
        require(not str(path).startswith(("\\\\?\\", "\\\\.\\")), "device namespace path")
        require(not path.drive or path.is_absolute(), "drive-relative path")
    return path


def link(path, info=None):
    if info is None:
        return (os.path.islink(path) or getattr(os.path, "isjunction", lambda p: False)(path)
                or link(path, path.lstat()))
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_reparse_tag", 0) in TAGS


def checked(path):
    path = lexical(lexical(allowed_path(path)).absolute())
    root = ALLOWED_ROOT.get()
    if root is not None:
        # A lexical alias from outside to inside still violates the existing no-link rule.
        require(path.is_relative_to(root), f"link in path: {path}")
    for part in (*reversed(path.parents), path):
        if root is not None and not part.is_relative_to(root):
            continue
        try:
            info = part.lstat()
        except FileNotFoundError:
            break
        require(not link(part, info), f"link in path: {part}")
    return path


def below(path, base):
    return path != base and path.is_relative_to(base)


def confined(base, path):
    allowed_path(base / path)
    path = lexical(path)
    absolute = lexical((base / path).absolute())
    require(below(absolute, base), f"outside {base.name}: {path}")
    checked(absolute)
    require(below(Path(os.path.realpath(absolute)), Path(os.path.realpath(base))),
            f"outside real {base.name}: {path}")
    return absolute


def process_root(target):
    target = checked(target)
    process = confined(target, PROCESS)
    require(process.is_dir(), f"missing {PROCESS} in {target}")
    return process


def item_path(target, value):
    allowed_path(target / value)
    path = lexical(value)
    require(not path.anchor, "item must be relative to target")
    return confined(target / PROCESS, target / path)


def relative(path, target):
    return path.relative_to(target).as_posix()


def process_value(target, value):
    path = Path(value)
    if path.is_absolute() or (path.parts and path.parts[0].casefold() == PROCESS.casefold()):
        return target / path
    return target / PROCESS / path


def process_arg(target, value):
    candidate = allowed_path(process_value(target, value))
    lexical(value)
    return confined(target / PROCESS, candidate)


def protected(path, process):
    return any(matches(p, PROTECTED + ARTIFACTS) for p in path.relative_to(process).parts)


def write_new(path, data):
    checked(path)
    try:
        with path.open("xb") as out:
            out.write(data)
    except FileExistsError:
        raise Refusal(f"already exists: {path}") from None


def replace_bytes(path, data):
    checked(path)
    temp = path.with_name(".recycler-write-" + uuid4().hex)
    write_new(temp, data)
    try:
        os.replace(allowed_path(temp), allowed_path(path))
    finally:
        if allowed_path(temp).exists():
            temp.unlink()


@contextmanager
def locked(process):
    # OS releases the advisory lock even if a process dies. The inode stays in place.
    path = confined(process, LOCK)
    with path.open("a+b") as lockfile:
        try:
            if os.name == "nt":
                lockfile.seek(0)
                msvcrt.locking(lockfile.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Refusal("another recycler command is active") from None
        yield


def read_json(path):
    try:
        return json.loads(checked(path).read_bytes())
    except (FileNotFoundError, UnicodeError, json.JSONDecodeError) as exc:
        raise Refusal(f"missing or invalid record {path.name}: {exc}") from None


def next_name(parent, prefix, suffixes):
    version = 1
    while True:
        stem = parent / f"{prefix}_v{version}"
        if not any(os.path.lexists(allowed_path(str(stem) + suffix)) for suffix in suffixes):
            return stem
        version += 1


def side(path, suffix):
    return allowed_path(path.with_name(path.stem + suffix))


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def hashed(path, info=None):
    allowed_path(path)
    info = info or path.lstat()
    require(stat.S_ISREG(info.st_mode) and not link(path, info), f"not a plain file: {path}")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    result = hashlib.sha256()
    with os.fdopen(os.open(path, flags), "rb") as src:
        opened = os.fstat(src.fileno())
        # Windows directory enumeration can omit inode or return zero for it.
        if (opened.st_size, opened.st_mtime_ns) != (info.st_size, info.st_mtime_ns):
            raise OSError(f"changed while opening {path}")
        for block in iter(lambda: src.read(CHUNK), b""):
            result.update(block)
        if identity(opened) != identity(os.fstat(src.fileno())):
            raise OSError(f"changed while hashing {path}")
    return result.hexdigest()


def walk(root, issue, prune=lambda path: False):
    """Yield lstat information. Call prune only after yielding a real directory."""
    pending = [root]
    while pending:
        directory = pending.pop()
        try:
            checked(directory)
            with os.scandir(directory) as entries:
                for entry in entries:
                    path = allowed_path(directory / entry.name)
                    if entry.name.casefold() == HISTORY:
                        issue("history", path)
                        continue
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        issue("unreadable", path)
                        continue
                    if link(path, info):
                        issue("link", path)
                    elif stat.S_ISDIR(info.st_mode):
                        yield path, info
                        if not prune(path):
                            pending.append(path)
                    elif stat.S_ISREG(info.st_mode):
                        yield path, info
                    else:
                        issue("unreadable", path)
        except OSError:
            issue("unreadable", directory)


def iso_ns(ns):
    return datetime.fromtimestamp(ns // 1_000_000_000).astimezone().replace(
        microsecond=(ns % 1_000_000_000) // 1000).isoformat() if ns is not None else ""


def inspect_folder(path, content=True, visit=None):
    rows = []
    problems = defaultdict(list)
    protected_entries = []
    def issue(kind, entry):
        problems[kind].append(relative(entry, path) if entry != path else ".")

    for entry, info in walk(path, issue):
        rel = relative(entry, path)
        if matches(entry.name, PROTECTED + ARTIFACTS):
            protected_entries.append(rel)
        if stat.S_ISDIR(info.st_mode):
            continue
        try:
            sha = hashed(entry, info) if content else ""
        except (OSError, Refusal):
            issue("unreadable", entry)
            continue
        rows.append(dict(path=rel, size=info.st_size, st_mtime_ns=info.st_mtime_ns, sha256=sha))
        if visit:
            visit(entry, info)
    rows.sort(key=lambda row: row["path"])
    generation = hashlib.sha256()
    for row in rows:
        generation.update(canonical(row) + b"\n")
    latest = max((row["st_mtime_ns"] for row in rows), default=None)
    unreadable = sorted(problems["unreadable"])
    blockers = []
    if unreadable:
        blockers.append(f"unreadable: {len(unreadable)} folders/files")
    if problems["link"]:
        blockers.append("link inside: " + ", ".join(sorted(problems["link"])))
    if problems["history"] or protected_entries:
        blockers.append("protected content")
    if not content:
        blockers.append("inspected without content hashes")
    return rows, dict(files=len(rows), bytes=sum(r["size"] for r in rows),
                      newest_write_ns=latest, newest_write=iso_ns(latest),
                      generation=generation.hexdigest(), unreadable_count=len(unreadable),
                      unreadable_paths=unreadable[:50], links=sorted(problems["link"]),
                      size_lower_bound=bool(unreadable or problems["history"]), blockers=blockers)


def new_item(path, kind, target):
    return dict(kind=kind, path=relative(path, target), status="kept", action="keep",
                reason="retained (not reviewed for removal)", blockers=[], notes=[],
                provenance=[], regenerate_from=[], recipe="", transcript_lines=[],
                transcript_count=0, pointers=[], files=0, bytes=0, size_lower_bound=False,
                newest_write="", newest_write_ns=None, destination="kept in place",
                expiry="", approval_date="")


def text_encoding(sample):
    if sample.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    if sample.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if sample[:100].count(b"\x00") > 5:
        return "utf-16-le" if sample[1:2] == b"\x00" else "utf-16-be"
    return "utf-8"


def lines(path):
    with allowed_path(path).open("rb") as stream:
        encoding = text_encoding(stream.read(256))
    with allowed_path(path).open(encoding=encoding, errors="surrogateescape") as stream:
        yield from stream


def tokens(name):
    return set(VERSION.findall(name))


def file_ref(line, source, dest, target):
    """Match complete file paths, including quoted paths containing spaces."""
    flags = re.I if os.name == "nt" else 0
    spellings = {dest.as_posix(), relative(dest, target), relative(dest, target / PROCESS)}
    try:
        spellings.add(Path(os.path.relpath(dest, source.parent)).as_posix())
    except ValueError:
        pass
    for spelling in spellings:
        if re.search(r"(?<![\w./-])(?:\./)?" + re.escape(spelling) + r"(?![\w./-])", line, flags):
            return True
    # Also accept normalized relative paths with dot segments.
    for match in re.finditer(r'''["'`]([^"'`]+)["'`]|([^\s"'`<>()\[\]{},;|=]+)''', line):
        raw = (match.group(1) or match.group(2)).rstrip(".:")
        if Path(raw).name.lower() != dest.name.lower():
            continue
        if any(Path(os.path.normpath(base / raw)) == dest
               for base in (source.parent, target, target / PROCESS)):
            return True
    return False


def scan_references(target, folders, dupes, files, extra, patterns, skipped, failures):
    by_name = defaultdict(list)
    for path in folders:
        key = os.path.normcase(path.name)
        by_name[key].append(path)
    flags = re.I if os.name == "nt" else 0
    names = sorted(by_name, key=len, reverse=True)
    find_folder = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, names)) + r")(?!\w)", flags) if names else None
    by_leaf = defaultdict(list)
    for path in dupes:
        by_leaf[os.path.normcase(path.name)].append(path)
    leaf_names = sorted(by_leaf, key=len, reverse=True)
    find_file = re.compile("|".join(map(re.escape, leaf_names)), flags) if leaf_names else None
    record_parents = {p.parent for p in folders} | {target / PROCESS}
    for source, (size, owner) in files.items():
        transcript = matches(source.name, patterns["transcripts"])
        named_record = transcript or matches(source.name, patterns["briefs"])
        record = source in extra or (owner is None and source.parent in record_parents and named_record
                                     and source.is_relative_to(target / PROCESS))
        text = source.suffix.lower() in EXTENSIONS
        searchable = text and size < LIMIT
        if text and not searchable:
            skipped.append(relative(source, target))
        if not (record or searchable or (transcript and size < LIMIT)):
            continue
        source_rel = relative(source, target)
        try:
            for number, raw in enumerate(lines(source), 1):
                line = re.sub(r"\\+", "/", raw)
                citation = dict(file=source_rel, line=number, text=raw.strip()[:200])
                seen = {}
                for match in find_folder.finditer(line) if find_folder else ():
                    inside = bool(re.match(r"""/+[^/\s"'`<>|]""", line[match.end():]))
                    for dest in by_name[os.path.normcase(match.group(1))]:
                        seen[dest] = seen.get(dest, False) or inside
                for dest, inside in seen.items():
                    item = folders[dest]
                    if record and (source in extra or source.parent in {dest.parent, target / PROCESS}):
                        item["provenance"].append(citation)
                    if owner == dest:
                        continue
                    if transcript and (record or searchable or size < LIMIT):
                        item["transcript_lines"].append(citation)
                    elif searchable:
                        if inside and owner is None:
                            item["pointers"].append(citation)
                            item["blockers"].append(f"inbound pointer from {source_rel}:{number}")
                        else:
                            item["notes"].append(dict(citation, reason="candidate reference" if owner else "bare mention"))
                if searchable and not transcript and find_file:
                    leaves = {os.path.normcase(m.group()) for m in find_file.finditer(line)}
                    for leaf in leaves:
                        for dest in by_leaf[leaf]:
                            if dest == source or not file_ref(line, source, dest, target):
                                continue
                            item = dupes[dest]
                            item["pointers"].append(citation)
                            item["blockers"].append(f"inbound pointer from {source_rel}:{number}")
        except (OSError, UnicodeError):
            skipped.append(source_rel)
            if owner is None:
                failures.add(source_rel)
            else:
                folders[owner]["blockers"].append(f"unreadable text: {source_rel}")
                folders[owner]["size_lower_bound"] = True


def list_hash(doc):
    body = {k: v for k, v in doc.items() if k != "list_sha256"}
    body["items"] = [{k: v for k, v in item.items() if k not in {"approval_date", "expiry"}}
                     for item in doc["items"]]
    return digest(canonical(body))


def md_cell(value):
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ").encode(
        "utf-8", "backslashreplace").decode("utf-8")


def render(doc, path, approval=None):
    totals = doc["totals"]
    lower = ">= " if totals["blocked_lower_bound"] else ""
    out = [f"# {path.stem}", "", "Nothing is removed until the user approves this list.", "",
           f"Target `{doc['target']}` · {doc['stage']} · {doc['created']}",
           f"Deletion would free {totals['delete_bytes']} logical bytes. "
           f"Blocked items contain {lower}{totals['blocked_bytes']} bytes.",
           "", SCOPE, "", "## Not searched", ""]
    out.extend(doc["not_searched"] or ["None within the stated size and extension limits."])
    if approval:
        out.extend(["", f"Approved by {md_cell(approval['by'])} on {approval['time']}.",
                    md_cell(approval["quote"])])
    for status in ("removable", "blocked"):
        out += ["", "## " + status.capitalize(), "",
                "| ID | Path | Files | Bytes | Newest write | Action and reason | Destination | Expiry | Approval date |",
                "|---|---|---:|---:|---|---|---|---|---|"]
        for item in doc["items"]:
            if item["status"] != status:
                continue
            mark = ">= " if item["size_lower_bound"] else ""
            reason = item["reason"]
            if item["regenerate_from"]:
                reason += ". Regenerate from " + ", ".join(item["regenerate_from"])
            if item["recipe"]:
                reason += ". Recipe: " + item["recipe"]
            if item["provenance"]:
                cite = item["provenance"][0]
                reason += f". Cited by {cite['file']}:{cite['line']} {cite['text']}"
            if item["action"] == "hold":
                reason += ". " + HOLD_TERM
            row = [item["id"], item["path"], mark + str(item["files"]), mark + str(item["bytes"]),
                   mark + item["newest_write"], item["action"] + " · " + reason, item["destination"],
                   item["expiry"] or ("approval date + hold days" if item["action"] == "hold" else ""),
                   item["approval_date"]]
            out.append("| " + " | ".join(map(md_cell, row)) + " |")
    out += ["", "## Transcript lines naming this folder (not blockers)", ""]
    for item in doc["items"]:
        if item["kind"] == "folder":
            out.append(f"- {item['id']} `{item['path']}`: {item['transcript_count']}")
            for cite in item["transcript_lines"][:5]:
                out.append(f"  - {cite['file']}:{cite['line']} {md_cell(cite['text'])}")
    out += ["", "## Kept", ""]
    counts = Counter(str(Path(i["path"]).parent.as_posix()) for i in doc["items"] if i["status"] == "kept")
    out.extend(f"- `{folder}`: {count} files" for folder, count in sorted(counts.items()))
    out += ["", "## Lesson drafts", ""]
    for lesson in doc["lessons"]:
        out += [f"- {lesson['id']} `{lesson['draft']}` from `{lesson['source']}` "
                f"lines {lesson['lines']}, SHA-256 `{lesson['source_sha256']}`"]
    if not approval:
        out += ["", "After the user approves all removable items, substitute the verbatim answer. "
                "Use the named IDs for a partial approval and include the user's disposal and lesson choices.",
                "", "```", f'python "{Path(__file__).absolute()}" approve --list "{path}" '
                '--by "<approver>" --quote "<verbatim answer>" --items removable', "```"]
    return ("\n".join(out) + "\n").encode("utf-8", "backslashreplace")


def inventory(target, pats):
    process = target / PROCESS
    folders, ordinary, texts = {}, {}, {}
    failures, skips, special = set(), [], {}
    def issue(kind, path):
        if kind == "unreadable":
            failures.add(relative(path, target))
        if kind != "history" and below(path, process):
            special[path] = kind
        skips.append(relative(path, target))

    def ignore(path):
        return matches(path.name, ARTIFACTS) or path in folders

    for path, info in walk(process, issue, ignore):
        if matches(path.name, ARTIFACTS):
            continue
        if stat.S_ISDIR(info.st_mode):
            if (not protected(path, process) and matches(path.name, pats["include"])
                    and not matches(path.name, pats["exclude"])):
                folders[path] = new_item(path, "folder", target)
        else:
            ordinary[path] = info
            texts[path] = (info.st_size, None)
    for name in ("10.INPUT", "30.OUTPUT"):
        base = allowed_path(target / name)
        if not os.path.lexists(base):
            continue
        checked(base)
        for path, info in walk(base, issue):
            if stat.S_ISREG(info.st_mode) and path.suffix.lower() in EXTENSIONS:
                texts[path] = (info.st_size, None)
    return folders, ordinary, texts, failures, skips, special


def decision_choices(raw, target):
    try:
        choices = json.loads(raw) if raw.lstrip().startswith("{") else read_json(process_arg(target, raw))
    except json.JSONDecodeError as exc:
        raise Refusal(f"invalid decisions: {exc}") from None
    require(isinstance(choices, dict), "expected decisions object")
    return choices


def decisions_for(args, target, ordinary):
    if not args.decisions:
        return {}
    require(args.stage == "finished", "decisions require finished stage")
    result = {}
    for name, decision in decision_choices(args.decisions, target).items():
        path = process_arg(target, name)
        require(isinstance(decision, dict) and decision.get("action") in ("keep", "remove")
                and isinstance(decision.get("reason"), str) and decision["reason"].strip(),
                f"invalid decision: {name}")
        if decision["action"] == "remove":
            require(not protected(path, target / PROCESS), f"protected removal decision: {name}")
        require(path in ordinary, f"decision is not an individual process file: {name}")
        result[path] = decision
    return result


def individual_files(target, args, ordinary, decisions):
    sizes = Counter(info.st_size for path, info in ordinary.items() if not protected(path, target / PROCESS))
    items = {}
    groups = defaultdict(list)
    for path, info in ordinary.items():
        dupe_test = args.dupes and sizes[info.st_size] > 1 and not protected(path, target / PROCESS)
        if args.stage != "finished" and not dupe_test:
            continue
        item = new_item(path, "file", target)
        items[path] = item
        item.update(files=1, bytes=info.st_size, newest_write_ns=info.st_mtime_ns,
                    newest_write=iso_ns(info.st_mtime_ns), sha256="")
        if args.no_content_hash:
            item["blockers"].append("inspected without content hashes")
        else:
            try:
                item["sha256"] = hashed(path, info)
            except (OSError, Refusal):
                item["blockers"].append("unreadable: 1 folders/files")
                item.update(unreadable_paths=[item["path"]], unreadable_count=1, size_lower_bound=True)
            if dupe_test and item["sha256"]:
                groups[(info.st_size, item["sha256"])].append(path)
    dupes = {}
    for group in groups.values():
        if len(group) < 2:
            continue
        ordered = sorted(group, key=lambda p: (len(items[p]["path"]), items[p]["path"]))
        keeper = ordered[0]
        require(decisions.get(keeper, {}).get("action") != "remove",
                f"remove decision conflicts with retained exact copy: {keeper.name}")
        for path in ordered[1:]:
            item = items[path]
            kept = relative(keeper, target)
            item.update(status="removable", action="delete", reason=f"exact copy of {kept}", kept_copy=kept)
            dupes[path] = item
    for path, decision in decisions.items():
        item = items[path]
        item["reason"] = decision["reason"]
        if decision["action"] == "remove":
            item.update(status="removable", action="hold")
        else:
            item.update(status="kept", action="keep")
    if args.stage == "unfinished":
        items = {p: i for p, i in items.items() if p in dupes}
    return items, dupes


def inspect_cmd(args, target):
    process = target / PROCESS
    pats = dict(include=args.pattern or PATTERNS, exclude=args.exclude_pattern or EXCLUDES,
                transcripts=args.transcript_pattern or TRANSCRIPTS, briefs=args.brief_pattern or BRIEFS,
                protected=PROTECTED)
    folders, ordinary, texts, failures, skipped, special = inventory(target, pats)
    decisions = decisions_for(args, target, ordinary)
    items, dupes = individual_files(target, args, ordinary, decisions)
    extra = set()
    for value in args.record:
        record = confined(target, value)
        require(record.is_file(), f"missing record: {value}")
        extra.add(record)
        texts[record] = (record.stat().st_size, None)
    recipes = {}
    for value in args.recipe:
        name, sep, recipe = value.partition("=")
        require(sep and recipe.strip(), "expected --recipe path=text")
        key = process_arg(target, name)
        require(key in folders, f"recipe does not name a candidate: {name}")
        recipes[key] = recipe
    stem = next_name(process, stamp() + "_" + target.name + "_recycler_list", [".json", ".md", ".manifests"])
    listpath = Path(str(stem) + ".json")
    manifests = allowed_path(Path(str(stem) + ".manifests"))
    manifests.mkdir()
    for number, (path, item) in enumerate(sorted(folders.items()), 1):
        def visit(entry, info):
            if entry.suffix.lower() in EXTENSIONS:
                texts[entry] = (info.st_size, path)
        rows, fields = inspect_folder(path, not args.no_content_hash, visit)
        item.update(fields)
        manifest = allowed_path(manifests / f"folder_{number}.jsonl.gz")
        with gzip.open(manifest, "xb") as out:
            for row in rows:
                out.write(canonical(row) + b"\n")
        item["manifest"] = relative(manifest, target)
        item["recipe"] = recipes.get(path, "")
        item["regenerate_from"] = sorted(relative(s, target) for s in ordinary
                                         if s.parent == path.parent and tokens(s.name) & tokens(path.name)
                                         and matches(s.name, pats["briefs"] + pats["transcripts"]))
        if not (item["regenerate_from"] or item["recipe"]):
            item["blockers"].append("no regeneration source")
        item.update(action="delete", status="removable", reason="regenerable harness output")
    scan_references(target, folders, dupes, texts, extra, pats, skipped, failures)
    for item in folders.values():
        if not item["provenance"]:
            item["blockers"].append("no provenance")
        item["transcript_count"] = len(item["transcript_lines"])
    items.update(folders)
    if args.stage == "finished":
        for path, kind in special.items():
            item = new_item(path, "file", target)
            item.update(sha256="", blockers=[f"{kind}: {item['path']}"], size_lower_bound=True)
            items[path] = item
    hold_root = next_name(process, stamp() + "_recycler_hold", [""])
    ordered = sorted(items.values(), key=lambda i: i["path"])
    for n, item in enumerate(ordered, 1):
        item["id"] = f"R{n:03}"
        if failures and item["action"] != "keep":
            item["blockers"].extend("pointer search incomplete: " + f for f in sorted(failures))
        if item["blockers"]:
            item.update(status="blocked", action="keep", reason="; ".join(item["blockers"]))
        if item["action"] == "delete":
            item["destination"] = "deleted on approval"
        elif item["action"] == "hold":
            item["destination"] = relative(allowed_path(hold_root / item["path"]), target)
    totals = {}
    for status in ("removable", "blocked", "kept"):
        selected = [i for i in ordered if i["status"] == status]
        totals[status + "_count"] = len(selected)
        totals[status + "_bytes"] = sum(i["bytes"] for i in selected)
    totals["blocked_lower_bound"] = any(i["size_lower_bound"] for i in ordered if i["status"] == "blocked")
    totals["delete_bytes"] = sum(i["bytes"] for i in ordered if i["action"] == "delete")
    doc = dict(target=str(target), stage=args.stage, created=now().isoformat(), engine_version=ENGINE_VERSION,
               patterns=pats, items=ordered, totals=totals, pointer_search_scope=SCOPE,
               not_searched=sorted(set(skipped) | failures), lessons=[], hold_root=relative(hold_root, target))
    if args.lessons_from:
        require(args.stage == "finished", "lesson drafts require finished stage")
        previous = checked(args.lessons_from)
        require(previous.parent == process, "lesson list belongs to another target")
        old = load_list(previous, target)
        for lesson in old["lessons"]:
            data = draft_bytes(old, target, lesson)
            install_draft(doc, target, lesson.copy(), data)
    doc["list_sha256"] = list_hash(doc)
    write_new(listpath, json_text(doc).encode())
    write_new(listpath.with_suffix(".md"), render(doc, listpath))
    print(listpath, listpath.with_suffix(".md"), json.dumps(totals), sep="\n")


def list_location(value):
    path = lexical(lexical(allowed_path(value)).absolute())
    require(path.parent.name == PROCESS and re.fullmatch(r"\d{8}_.+_recycler_list_v[1-9]\d*\.json", path.name),
            "expected a dated recycler list in 20.PROCESS")
    target = path.parent.parent
    process_root(target)
    return confined(target / PROCESS, path), target


def check_list_paths(doc, target):
    """A list can outlive the directories and links present at inspection."""
    allowed_path(doc["target"])
    hold = allowed_path(target / doc["hold_root"])
    if "lessons_dir" in doc:
        allowed_path(target / doc["lessons_dir"])
    for lesson in doc["lessons"]:
        allowed_path(target / lesson["source"])
        allowed_path(target / lesson["draft"])
    evidence = set(doc["not_searched"])
    for item in doc["items"]:
        path = allowed_path(target / item["path"])
        for field in ("manifest", "kept_copy"):
            if field in item:
                allowed_path(target / item[field])
        if item["status"] == "removable":
            allowed_path(hold / item["path"])
        if item["action"] == "hold":
            allowed_path(target / item["destination"])
        if item["kind"] == "folder":
            for child in item.get("links", []) + item.get("unreadable_paths", []):
                allowed_path(path / child)
        evidence.update(item["regenerate_from"])
        for field in ("provenance", "transcript_lines", "pointers", "notes"):
            evidence.update(citation["file"] for citation in item[field])
    for value in evidence:
        allowed_path(target / value)


def load_list(path, target):
    doc = read_json(path)
    require(isinstance(doc, dict) and isinstance(doc.get("items"), list)
            and doc.get("list_sha256") == list_hash(doc), "list hash differs")
    if ALLOWED_ROOT.get() is not None:
        check_list_paths(doc, target)
    require(Path(doc["target"]) == target, "list target differs from its location")
    require(doc["stage"] in {"finished", "unfinished"}, "invalid stage")
    require(re.fullmatch(r"20\.PROCESS/\d{8}_recycler_hold_v[1-9]\d*", doc["hold_root"]), "invalid hold root")
    for item in doc["items"]:
        raw = lexical(item["path"])
        require(not raw.anchor and len(raw.parts) > 1 and raw.parts[0] == PROCESS, "outside 20.PROCESS")
        if item["status"] == "removable":
            require(not protected(target / raw, target / PROCESS), "protected item")
    return doc


def ids(value, allowed):
    parts = [word.strip() for word in value.split(",")] if value else []
    require(len(parts) == len(set(parts)) and all(p in allowed for p in parts), "unknown or repeated id")
    return parts


def install_draft(doc, target, lesson, data):
    if "lessons_dir" not in doc:
        folder = next_name(target / PROCESS, stamp() + "_recycler_lessons", [""])
        folder.mkdir()
        doc["lessons_dir"] = relative(folder, target)
    folder = item_path(target, doc["lessons_dir"])
    number = len(doc["lessons"]) + 1
    draft = folder / f"lesson_{number:02}.md"
    write_new(draft, data)
    lesson.update(id=f"L{number:03}", draft=relative(draft, target), sha256=digest(data))
    doc["lessons"].append(lesson)


def draft_bytes(doc, target, lesson):
    folder = item_path(target, doc["lessons_dir"])
    path = item_path(target, lesson["draft"])
    require(path.parent == folder and re.fullmatch(r"lesson_\d+\.md", path.name), "invalid draft path")
    data = path.read_bytes()
    require(digest(data) == lesson["sha256"], f"draft hash mismatch: {lesson['id']}")
    return data


def draft_cmd(args, path, target, doc):
    require(doc["stage"] == "finished", "lessons require finished stage")
    require(not os.path.lexists(side(path, ".recycler-approval.json")), "list already approved")
    source = confined(target, args.source)
    require(not any(source.is_relative_to(target / p) for p in ("10.INPUT", "30.OUTPUT")),
            "input and output are read only for pointer searches")
    require(source.is_file() and not matches(source.name, ARTIFACTS), "invalid lesson source")
    match = re.fullmatch(r"([1-9]\d*)-([1-9]\d*)", args.lines)
    require(match and args.text.strip(), "expected inclusive line range and lesson text")
    first, last = map(int, match.groups())
    raw = source.read_bytes()
    try:
        content = raw.decode(text_encoding(raw[:256])).splitlines(keepends=True)
    except UnicodeError:
        raise Refusal("lesson source must be text") from None
    require(first <= last <= len(content), "lesson line range outside source")
    title = args.title or args.text.splitlines()[0][:100]
    name = relative(source, target)
    sha = digest(raw)
    excerpt = "".join(content[first - 1:last])
    data = (f"# {title}\n\n{args.text}\n\nSource: {name}\nLines: {args.lines}\n"
            f"Source SHA-256: {sha}\n\n## Source excerpt\n\n" + excerpt).encode()
    install_draft(doc, target, dict(title=title, source=name, lines=args.lines, source_sha256=sha), data)
    doc["list_sha256"] = list_hash(doc)
    replace_bytes(path, json_text(doc).encode())
    replace_bytes(path.with_suffix(".md"), render(doc, path))
    print(doc["lessons"][-1]["id"], doc["lessons"][-1]["draft"])


def signed(record):
    return dict(record, record_sha256=digest(canonical(record)))


def bound(path, doc):
    record = read_json(path)
    signature = record.pop("record_sha256", None)
    require(record.get("list_sha256") == doc["list_sha256"], "record belongs to another list hash")
    require(signature == digest(canonical(record)), "record hash differs")
    return record


def authority(args):
    require(args.by and args.by.strip() and args.quote and args.quote.strip(), "by and verbatim quote required")


def approve_cmd(args, path, target, doc):
    authority(args)
    approval_path = side(path, ".recycler-approval.json")
    require(not os.path.lexists(approval_path), "second approval refused; inspect a new list")
    by_id = {i["id"]: i for i in doc["items"]}
    selected = ([i for i in by_id if by_id[i]["status"] == "removable"] if args.items == "removable"
                else ids(args.items, by_id))
    permanent = ids(args.permanent, selected)
    lesson_ids = {l["id"] for l in doc["lessons"]}
    approved = ids(args.lessons, lesson_ids)
    declined = ids(args.lessons_declined, lesson_ids)
    require(not set(approved) & set(declined), "contradictory lesson decisions")
    require(selected or approved or declined, "empty approval")
    require(0 <= args.hold_days <= (date.max - date.today()).days, "invalid hold period")
    time = now()
    expiry = (time.date() + timedelta(days=args.hold_days)).isoformat()
    actions = {}
    for id_ in selected:
        item = by_id[id_]
        require(item["status"] == "removable" and not item["blockers"], f"{id_} is {item['status']}")
        disposal = item["action"]
        if id_ in permanent:
            disposal = "delete"
        elif args.disposal == "hold":
            disposal = "hold"
        actions[id_] = disposal
        item["action"] = disposal
        item["approval_date"] = time.isoformat()
        item["destination"] = "deleted on approval" if disposal == "delete" else doc["hold_root"] + "/" + item["path"]
        item["expiry"] = expiry if disposal == "hold" else ""
    for item in doc["items"]:
        if item["status"] == "removable" and item["id"] not in actions:
            item.update(status="kept", action="keep", reason="not approved", destination="kept in place")
    doc["totals"]["delete_bytes"] = sum(i["bytes"] for i in by_id.values() if i["action"] == "delete")
    record = dict(list_sha256=doc["list_sha256"], by=args.by, quote=args.quote, time=time.isoformat(),
                  items=actions, permanent=permanent, hold_days=args.hold_days, expiry=expiry,
                  lessons=approved, lessons_declined=declined)
    write_new(side(path, ".approved.md"), render(doc, path, record))
    write_new(approval_path, json_text(signed(record)).encode())
    print("Approved", ", ".join(selected), approval_path)


def approved_record(path, doc):
    record = bound(side(path, ".recycler-approval.json"), doc)
    by_id = {i["id"]: i for i in doc["items"]}
    for key, action in record["items"].items():
        item = by_id.get(key)
        require(item and item["status"] == "removable" and not item["blockers"]
                and action in {"hold", "delete"}, "invalid approved item")
        require(action != "delete" or item["action"] == "delete" or key in record["permanent"],
                "residue needs named permanent approval")
    return record


def manifest_rows(target, listpath, item):
    manifest = item_path(target, item["manifest"])
    require(manifest.parent == side(listpath, ".manifests"), "manifest belongs to another list")
    sha = hashlib.sha256()
    rows = {}
    try:
        with gzip.open(manifest, "rb") as stream:
            for line in stream:
                sha.update(line)
                row = json.loads(line)
                if ALLOWED_ROOT.get() is not None:
                    allowed_path(target / item["path"] / row["path"])
                rows[row["path"]] = row["sha256"]
    except (OSError, EOFError, ValueError) as exc:
        raise Refusal(f"unreadable manifest: {exc}") from None
    require(sha.hexdigest() == item["generation"] and len(rows) == item["files"], "manifest hash differs")
    return rows


def verify(path, item, expected, held=False):
    checked(path)
    changes = []
    if item["kind"] == "folder":
        require(path.is_dir(), "folder missing")
        rows, current = inspect_folder(path)
        changes += current["blockers"]
        keys = ("files", "bytes") if held else ("files", "bytes", "newest_write_ns", "generation")
        changes += [key for key in keys if current[key] != item[key]]
        if held and {r["path"]: r["sha256"] for r in rows} != expected:
            changes.append("sha256")
    else:
        info = path.lstat()
        if info.st_size != item["bytes"]:
            changes.append("bytes")
        if hashed(path, info) != item["sha256"]:
            changes.append("sha256")
    if changes:
        raise Refusal("changed since approval (" + ", ".join(changes) + ")")


def delete_tree(process, path, expected):
    """Delete only inventoried files. Check real containment before each descent."""
    errors = []
    removed = []
    def remove(entry):
        try:
            confined(process, entry)
            info = entry.lstat()
            require(not link(entry, info), f"link inside: {entry}")
            if stat.S_ISDIR(info.st_mode):
                with os.scandir(entry) as children:
                    paths = []
                    for child in children:
                        childpath = allowed_path(entry / child.name)
                        lexical(childpath)
                        require(not link(childpath, child.stat(follow_symlinks=False)), f"link inside: {childpath}")
                        paths.append(childpath)
                for childpath in paths:
                    remove(childpath)
                confined(process, entry)
                os.rmdir(entry)
            else:
                key = relative(entry, path) if path != entry else "."
                require(key in expected and stat.S_ISREG(info.st_mode), f"unlisted file: {entry}")
                os.remove(entry)
                removed.append(info.st_size)
        except OSError as exc:
            errors.append(f"{entry}: {exc}")
    try:
        remove(path)
    except Refusal as exc:
        errors.append(str(exc))
    return sum(removed), errors


def move_verified(process, src, dst, item, expected):
    confined(process, src)
    confined(process, dst)
    require(not os.path.lexists(dst), "destination already exists")
    dst.parent.mkdir(parents=True, exist_ok=True)
    same = src.stat().st_dev == dst.parent.stat().st_dev
    if same:
        os.rename(src, dst)
        verify(dst, item, expected, held=True)
    else:
        # Never let shutil.move fall back to recursive deletion on a mount.
        if item["kind"] == "folder":
            dst.mkdir()
            def fail(kind, entry):
                raise Refusal(f"{kind}: {entry}")
            for entry, info in walk(src, fail):
                dest = confined(process, dst / entry.relative_to(src))
                if stat.S_ISDIR(info.st_mode):
                    dest.mkdir()
                else:
                    shutil.copy2(entry, dest, follow_symlinks=False)
        else:
            shutil.copy2(src, dst, follow_symlinks=False)
        verify(dst, item, expected, held=True)
        verify(src, item, expected, held=True)
        _, errors = delete_tree(process, src, expected)
        require(not errors, "partial move: " + " | ".join(errors))
    return same


class Journal:
    def __init__(self, path, doc, command, dry, approval, operator=None):
        self.path = side(path, ".recycler-outcome.json")
        self.listpath = path
        self.process = path.parent
        self.data = (bound(self.path, doc) if os.path.lexists(self.path)
                     else dict(list_sha256=doc["list_sha256"], runs=[], state={}))
        self.state = self.data["state"]
        self.run = dict(command=command, dry_run=dry, time=now().isoformat(),
                        by=(operator or approval)["by"], quote=(operator or approval)["quote"],
                        disk_free_before=shutil.disk_usage(allowed_path(self.process)).free, items=[],
                        bytes_freed=0, approved_removed_bytes=0)
        self.data["runs"].append(self.run)

    def save(self):
        replace_bytes(self.path, json_text(signed(self.data)).encode())

    def intent(self, key, state):
        # An interrupted action cannot replay an old approval against a new occupant.
        self.state[key] = state
        self.save()

    def add(self, item, outcome, freed=0, state=None, **fields):
        key = item["id"]
        if state:
            self.state[key] = state
        self.run["items"].append(dict(id=key, path=item["path"], outcome=outcome,
                                      bytes_freed=freed, **fields))
        self.run["bytes_freed"] += freed
        if outcome in ("deleted", "disposed") or (outcome == "held" and fields.get("same_device") is False):
            self.run["approved_removed_bytes"] += item["bytes"]
        if outcome.startswith(("left:", "partial:")):
            print("LEFT", key, outcome)
        self.save()

    def finish(self):
        run = self.run
        run["disk_free_after"] = shutil.disk_usage(allowed_path(self.process)).free
        run["disk_free_change"] = run["disk_free_after"] - run["disk_free_before"]
        run["matches_approved_bytes"] = run["bytes_freed"] == run["approved_removed_bytes"]
        report = next_name(self.process, stamp() + "_" + self.process.parent.name + "_recycler_report", [".md"])
        report = Path(str(report) + ".md")
        run["report"] = report.name
        self.save()
        lines_ = [f"# {run['command']} report", "", f"Dry run: {run['dry_run']}", "",
                  f"Bytes freed by item sum: {run['bytes_freed']}",
                  f"Drive free before: {run['disk_free_before']}; after: {run['disk_free_after']}; "
                  f"change: {run['disk_free_change']}",
                  f"Freed bytes equal the approved list's bytes for the removed items: "
                  f"{'yes' if run['matches_approved_bytes'] else 'no'}", ""]
        for row in run["items"]:
            lines_.append(f"- {row['id']} `{row['path']}`: {row['outcome']}; {row['bytes_freed']} bytes freed")
            if "hold_path" in row:
                lines_.append(f"  - `{row['hold_path']}`, expiry {row['expiry']}. " + HOLD_TERM)
                if row.get("same_device"):
                    lines_.append("  - 0 bytes freed (same disk)")
            lines_.extend("  - " + err for err in row.get("errors", []))
        write_new(report, ("\n".join(lines_) + "\n").encode("utf-8", "backslashreplace"))
        print(report, f"{run['bytes_freed']} bytes freed", sep="\n")


def expected_files(target, path, item):
    return manifest_rows(target, path, item) if item["kind"] == "folder" else {".": item["sha256"]}


def lesson_gate(doc, item, approval):
    decisions = set(approval["lessons"] + approval["lessons_declined"])
    for lesson in doc["lessons"]:
        src = Path(lesson["source"])
        if src == Path(item["path"]) or src.is_relative_to(Path(item["path"])):
            require(lesson["id"] in decisions, "lesson decision pending")


def removal(journal, process, path, item, expected, success):
    total, errors = delete_tree(process, path, expected)
    if errors:
        journal.add(item, f"partial: {len(errors)} paths not removed", total, "partial", errors=errors)
    else:
        journal.add(item, success, total, success)


def apply_cmd(args, path, target, doc, approval):
    by_id = {i["id"]: i for i in doc["items"]}
    process = target / PROCESS
    journal = Journal(path, doc, "apply", args.dry_run, approval)
    hold_root = item_path(target, doc["hold_root"])
    created = False
    for key, action in approval["items"].items():
        item = by_id[key]
        try:
            require(key not in journal.state, "approval already used or action interrupted")
            src = item_path(target, item["path"])
            require(not protected(src, process), "protected item")
            lesson_gate(doc, item, approval)
            expected = expected_files(target, path, item)
            if item.get("kept_copy"):
                keeper = item_path(target, item["kept_copy"])
                require(hashed(keeper) == item["sha256"], "retained exact copy missing or changed")
            verify(src, item, expected)
            if action == "hold":
                require(created or not os.path.lexists(hold_root), "planned hold path already exists")
                dst = confined(process, hold_root / item["path"])
                require(not os.path.lexists(dst), "hold destination exists")
            if args.dry_run:
                journal.add(item, "would " + action)
                continue
            if action == "delete":
                journal.intent(key, "deletion started")
                removal(journal, process, src, item, expected, "deleted")
            else:
                if not created:
                    hold_root.mkdir()
                    created = True
                journal.intent(key, "hold started")
                same = move_verified(process, src, dst, item, expected)
                journal.add(item, "held", 0 if same else item["bytes"], "held",
                            hold_path=relative(dst, target), expiry=approval["expiry"], same_device=same)
        except (OSError, Refusal) as exc:
            journal.add(item, "left: " + str(exc))
    journal.finish()


def holds_cmd(args, path, target, doc, approval):
    command = args.command
    operator = None
    if command == "dispose":
        authority(args)
        operator = dict(by=args.by, quote=args.quote)
        try:
            as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
        except ValueError:
            raise Refusal("invalid --as-of date") from None
    journal = Journal(path, doc, command, False, approval, operator)
    held = {i["id"]: i for i in doc["items"] if journal.state.get(i["id"]) == "held"
            and approval["items"].get(i["id"]) == "hold"}
    if args.item:
        require(args.item in held, "item is not held")
        selected = [held[args.item]]
    else:
        selected = list(held.values()) if date.fromisoformat(approval["expiry"]) <= as_of else []
    failures = []
    for item in selected:
        try:
            src = item_path(target, doc["hold_root"] + "/" + item["path"])
            expected = expected_files(target, path, item)
            verify(src, item, expected, held=True)
            if command == "restore":
                dst = item_path(target, item["path"])
                require(not os.path.lexists(dst), "original path exists")
                journal.intent(item["id"], "restore started")
                move_verified(target / PROCESS, src, dst, item, expected)
                journal.add(item, "restored", state="restored")
            else:
                journal.intent(item["id"], "disposal started")
                removal(journal, target / PROCESS, src, item, expected, "disposed")
        except (OSError, Refusal) as exc:
            failures.append(f"{item['id']} {exc}")
            journal.add(item, "left: " + str(exc))
    journal.finish()
    require(not failures, " | ".join(failures))


def deliver_cmd(args, target, doc, approval):
    directory = checked(args.lessons_dir)
    require(directory.is_dir(), "lessons directory must already exist")
    require(not directory.is_relative_to(target), "handoff needs an outside lessons directory")
    ready = []
    for lesson in doc["lessons"]:
        if lesson["id"] in approval["lessons"]:
            data = draft_bytes(doc, target, lesson)
            title = unicodedata.normalize("NFKD", lesson["title"]).encode("ascii", "ignore").decode().lower()
            slug = re.sub(r"[^a-z0-9]+", "-", title).strip("-")[:40].rstrip("-") or "lesson"
            ready.append((slug, data))
    for slug, data in ready:
        prefix = f"{stamp()}_lesson_{slug}"
        while True:
            dest = Path(str(next_name(directory, prefix, [".md"])) + ".md")
            try:
                with allowed_path(dest).open("xb") as out:
                    out.write(data)
                break
            except FileExistsError:
                continue
        print(dest)
    print(f"{len(ready)} lessons delivered")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refusal(message)


def parser():
    cli = Parser()
    cli.add_argument("--version", action="version", version=ENGINE_VERSION)
    commands = cli.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("--target", required=True)
    inspect.add_argument("--stage", choices=["finished", "unfinished"], required=True)
    for flag in ("dupes", "no-content-hash"):
        inspect.add_argument("--" + flag, action="store_true")
    for flag in ("pattern", "exclude-pattern", "transcript-pattern", "brief-pattern", "record", "recipe"):
        inspect.add_argument("--" + flag, action="append", default=[])
    inspect.add_argument("--decisions")
    inspect.add_argument("--lessons-from")
    for name in ("lesson-draft", "approve", "apply", "restore", "dispose", "deliver-lessons"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--list", required=True)
        if name in ("approve", "dispose"):
            cmd.add_argument("--by", required=True)
            cmd.add_argument("--quote", required=True)
        if name == "approve":
            cmd.add_argument("--items", required=True)
            cmd.add_argument("--permanent")
            cmd.add_argument("--lessons")
            cmd.add_argument("--lessons-declined")
            cmd.add_argument("--hold-days", type=int, default=30)
            cmd.add_argument("--disposal", choices=["delete", "hold"])
        elif name == "lesson-draft":
            for flag in ("source", "lines", "text"):
                cmd.add_argument("--" + flag, required=True)
            cmd.add_argument("--title")
        elif name == "apply":
            cmd.add_argument("--dry-run", action="store_true")
        elif name == "restore":
            cmd.add_argument("--item", required=True)
        elif name == "dispose":
            select = cmd.add_mutually_exclusive_group(required=True)
            select.add_argument("--item")
            select.add_argument("--expired", action="store_true")
            cmd.add_argument("--as-of")
        else:
            cmd.add_argument("--lessons-dir", required=True)
    return cli


def check_arguments(args):
    """Resolve supplied paths in their command-specific bases before opening a lock or audit log."""
    if args.command == "inspect":
        target = Path(allowed_path(args.target))
        for name in (PROCESS, "10.INPUT", "30.OUTPUT"):
            allowed_path(target / name)
        for value in args.record:
            allowed_path(target / value)
        for value in args.recipe:
            allowed_path(process_value(target, value.partition("=")[0]))
        if args.lessons_from:
            allowed_path(args.lessons_from)
        if args.decisions:
            if args.decisions.lstrip().startswith("{"):
                for name in decision_choices(args.decisions, target):
                    allowed_path(process_value(target, name))
            else:
                allowed_path(process_value(target, args.decisions))
    else:
        path = Path(allowed_path(args.list)).absolute()
        allowed_path(path.parent.parent)
        if args.command == "lesson-draft":
            allowed_path(path.parent.parent / args.source)
        elif args.command == "deliver-lessons":
            allowed_path(args.lessons_dir)


def start_audit():
    try:
        audit()
    except (Refusal, OSError) as error:
        sys.exit(f"REFUSED: audit log: {error}")


def main(argv=None, *, cli_audit=False):
    token = None
    try:
        setting = os.environ.get("RECYCLER_ALLOWED_ROOT")
        root = Path(os.path.realpath(setting or os.curdir)) if setting is not None else None
        token = ALLOWED_ROOT.set(root)
        if cli_audit and root is None:
            start_audit()
        args = parser().parse_args(argv)
        if root is not None:
            check_arguments(args)
            if cli_audit:
                start_audit()
        if args.command == "inspect":
            process = process_root(args.target)
            with locked(process):
                inspect_cmd(args, process.parent)
        else:
            path, target = list_location(args.list)
            if args.command == "deliver-lessons":
                doc = load_list(path, target)
                deliver_cmd(args, target, doc, approved_record(path, doc))
            else:
                with locked(path.parent):
                    doc = load_list(path, target)
                    if args.command == "approve":
                        approve_cmd(args, path, target, doc)
                    elif args.command == "lesson-draft":
                        draft_cmd(args, path, target, doc)
                    else:
                        approval = approved_record(path, doc)
                        if args.command == "apply":
                            apply_cmd(args, path, target, doc, approval)
                        else:
                            holds_cmd(args, path, target, doc, approval)
        return 0
    except (OutsideAllowedRoot, Refusal) as exc:
        print("REFUSED:", " ".join(str(exc).splitlines()), file=sys.stderr)
        return 2
    except Exception as exc:
        print("ERROR:", str(exc), file=sys.stderr)
        return 1
    finally:
        if token is not None:
            ALLOWED_ROOT.reset(token)


if __name__ == "__main__":
    sys.exit(main(cli_audit=True))
