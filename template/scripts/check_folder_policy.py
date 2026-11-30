"""Check folder-policy findings and create the explicitly requested data layout."""

import argparse
import csv
import json
import os
import re
import stat
import sys
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path, PurePath


@dataclass(frozen=True)
class Finding:
    level: str
    code: str
    path: str
    note: str = ""


GROUPS = {"project": "01.PROJECT", "operation": "10.OPERATION"}
GROUP_KIND = {os.path.normcase(group): kind for kind, group in GROUPS.items()}
ROOT_PATTERNS = {
    "project": re.compile(r"(?P<date>[0-9]{8})_(?P<slug>.+)"),
    "operation": re.compile(
        r"(?P<slug>.+)_(?P<date>[0-9]{8})_v[0-9]+\.[0-9]{2}"
    ),
}
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])", re.I | re.ASCII)
HAND_RUN = re.compile(r"[0-9]{8}_.+_run_v[0-9]+")
ENGINE_RUN = re.compile(r".+_[0-9]{8}_[0-9]{6}")
HOLD = re.compile(r"[0-9]{8}_recycler_hold_v[0-9]+")
BASELINE_FILE = re.compile(r".*_folder_exemptions_v([0-9]+(?:\.[0-9]+)*)\.csv")
STAGE = "folder_md_awaiting_max"
DESCRIPTION = "FOLDER.md"
SKIP_NAMES = {"__pycache__", "node_modules", "venv", "run", "runs", STAGE}
SCAN_HELP = (
    "scan takes no path; it checks every project and operation root of the workspace. "
    'Run "scan" alone from the workspace root, or add --hub <folder> to check another workspace.'
)


def _absolute(path, base=None):
    candidate = Path(path)
    if base is not None:
        candidate = Path(base) / candidate
    # Lexical normalization handles ".." without dereferencing a link or junction.
    return Path(os.path.normpath(candidate.absolute()))


def _junction(path):
    check = getattr(os.path, "isjunction", None)
    return check is not None and check(path)


def _linked(path):
    return os.path.islink(path) or _junction(path)


@contextmanager
def _reading(directory, on_skip):
    try:
        yield
    except OSError:
        if on_skip is None:
            raise
        on_skip(directory)


def _plain_dir(path, on_skip=None):
    if on_skip is None:
        return not _linked(path) and path.is_dir()
    # Optional group, process and staging directories may legitimately be absent.
    # stat() lets scan distinguish that case from an inaccessible directory.
    try:
        return not _linked(path) and stat.S_ISDIR(path.stat().st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        on_skip(path)
        return None


def _directory_entry(entry, on_skip=None):
    try:
        return (
            not entry.is_symlink()
            and entry.is_dir(follow_symlinks=False)
            and not _junction(entry.path)
        )
    except OSError:
        if on_skip is None:
            raise
        on_skip(entry.path)
        return None


def _file_entry(entry, on_skip):
    try:
        return entry.is_file(follow_symlinks=False)
    except OSError:
        if on_skip is None:
            raise
        on_skip(Path(entry.path).parent)
        return None


def _directories(parent, on_skip=None):
    if not _plain_dir(parent, on_skip):
        return []
    children = []
    with _reading(parent, on_skip), os.scandir(parent) as entries:
        children.extend(Path(e.path) for e in entries if _directory_entry(e, on_skip))
    return sorted(children)


def _kind(value):
    value = value.strip().casefold()
    for kind, group in GROUPS.items():
        if value in (kind, group.casefold()):
            return kind
    raise ValueError(f"unknown root kind {value!r}")


def _identity(name, kind):
    match = ROOT_PATTERNS[kind].fullmatch(name)
    return (match["slug"], match["date"]) if match else None


def load_exemptions(path) -> dict:
    """Map (kind, exact root name) to (slug, date token), or None for an unparsed root."""
    records = {}
    required = {"kind", "root_folder", "slug", "date_token", "operation_version"}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = required.difference(reader.fieldnames or ())
        if missing:
            raise ValueError(f"{path} lacks CSV columns {', '.join(sorted(missing))}")
        for row in reader:
            if any(row[field] is None for field in required):
                raise ValueError(f"incomplete exemption row {reader.line_num} in {path}")
            kind = _kind(row["kind"])
            name = row["root_folder"]
            if not name:
                raise ValueError(f"empty root name on row {reader.line_num} in {path}")
            slug, date = row["slug"], row["date_token"].strip()
            identity = (slug, date) if slug and date else _identity(name, kind)
            key = (kind, name)
            if key in records and records[key] != identity:
                raise ValueError(f"inconsistent exemption rows for {name!r} in {path}")
            records[key] = identity
    return records


def _baseline(hub, exemptions, on_skip=None):
    if exemptions is not None:
        if isinstance(exemptions, (str, os.PathLike)):
            return load_exemptions(exemptions)
        return exemptions
    if hub is None or not _plain_dir(hub, on_skip):
        return None

    candidates = []
    for project in _directories(hub / GROUPS["project"], on_skip):
        process = project / "20.PROCESS"
        if not _plain_dir(process, on_skip):
            continue
        with _reading(process, on_skip), os.scandir(process) as entries:
            for entry in entries:
                match = BASELINE_FILE.fullmatch(entry.name)
                if match and _file_entry(entry, on_skip):
                    version = tuple(int(n) for n in match[1].split("."))
                    candidates.append((version, entry.name, entry.path))
    for _, _, path in sorted(candidates, reverse=True):
        with _reading(Path(path).parent, on_skip):
            return load_exemptions(path)
    return None


def _illegal(name):
    return (
        name.endswith((".", " "))
        or any(ch in '<>:"/\\|?*' or ord(ch) < 32 for ch in name)
        or DEVICE.fullmatch(name.partition(".")[0].rstrip(" ")) is not None
    )


def _lineage_source(key, identity, baseline, from_root, hub):
    if identity is None:
        return None
    sources = baseline or {}
    if from_root is not None:
        old_name = Path(from_root).name
        sources = {k: v for k, v in sources.items() if k[1] == old_name}
        if baseline is None and hub is not None and _plain_dir(hub):
            # Enumerating actual roots also prevents OLDROOT from redirecting a lookup.
            for kind, group in GROUPS.items():
                for root in _directories(hub / group):
                    if root.name == old_name:
                        sources[kind, old_name] = _identity(old_name, kind)
    for source, old_identity in sources.items():
        if source != key and old_identity == identity:
            if source[0] != key[0] or key[0] == "operation":
                return source[1]
    return None


def _name_findings(name, kind, display, baseline, from_root=None, hub=None, scanning=False):
    records = baseline or {}
    key = (kind, name)
    identity = _identity(name, kind)
    if from_root is not None or key not in records:
        source = _lineage_source(key, identity, baseline, from_root, hub)
        if source is not None:
            note = f"retains the slug and date of {source}"
            if baseline is None:
                note += " (no exemption list)"
            return [Finding("exempt_lineage", "exempt_lineage", display, note)]
    if key in records:
        return [Finding("exempt", "exempt", display, "listed root")]

    level = "info" if scanning and baseline is None else "violation"
    suffix = " (no exemption list)" if baseline is None else ""
    findings = []

    def add(code, note):
        findings.append(Finding(level, code, display, note + suffix))

    if _illegal(name):
        add("illegal_name", "Windows-illegal root name")
    if identity is None:
        add("pattern", f"name does not match the {kind} root pattern")
    if len(name) > 40:
        add("name_over_40", f"root name has {len(name)} characters (limit 40)")
    if identity is not None and len(identity[0]) > 25:
        add("slug_over_25", f"slug has {len(identity[0])} characters (limit 25)")
    return findings or [Finding("ok", "root_name", display, "within root limits" + suffix)]


def check_root_name(name, kind=None, exemptions=None, from_root=None) -> list[Finding]:
    """Accept a basename or a path to a root. A container supplies its child's kind."""
    path = Path(name)
    parent_kind = GROUP_KIND.get(os.path.normcase(path.parent.name))
    # A raw basename can contain an illegal separator supplied for validation.
    basename = path.name if isinstance(name, PurePath) or parent_kind else os.fspath(name)
    hub = _absolute(path.parent.parent) if parent_kind else None
    baseline = _baseline(hub, exemptions)
    if kind is not None:
        kind = _kind(kind)
    elif parent_kind:
        kind = parent_kind
    else:
        kind = next(
            (k for k in GROUPS if (k, basename) in (baseline or {})),
            "operation" if _identity(basename, "operation") else "project",
        )
    return _name_findings(basename, kind, os.fspath(name), baseline, from_root, hub)


def _path_findings(path):
    length = len(str(path))
    if length > 240:
        return [Finding("warning", "path_over_240", str(path), f"{length} characters")]
    return []


def nested_run_findings(path, *, is_folder=True) -> list[Finding]:
    """Check directory components, including the final component for a folder."""
    path = Path(path)
    parts = (path if is_folder else path.parent).parts
    seen = False
    parent = ""
    for name in parts:
        if (
            name.casefold() in {"run", "runs"}
            or HAND_RUN.fullmatch(name)
            or (parent.casefold() == "_orchestrate" and ENGINE_RUN.fullmatch(name))
        ):
            if seen:
                return [Finding("warning", "nested_run", str(path), "inside nested run folders")]
            seen = True
        parent = name
    return []


def _exists_as_entry(path):
    if os.name == "nt" and _illegal(path.name):
        # Win32 can open a device or a trimmed alias without such a directory entry.
        if not _plain_dir(path.parent):
            return False
        with os.scandir(path.parent) as entries:
            return any(Path(e.name) == Path(path.name) for e in entries)
    return os.path.lexists(path)


def _proposed(path, hub, baseline, from_root, nested_run, is_folder):
    target = _absolute(path, hub)
    outside = not target.is_relative_to(hub)
    if _exists_as_entry(target):
        note = "already exists (outside hub)" if outside else "already exists"
        return [Finding("existing", "existing", str(target), note)]

    kind = None
    if target.parent.parent == hub:
        kind = GROUP_KIND.get(os.path.normcase(target.parent.name))
    if is_folder is None:
        separators = (os.sep, os.altsep) if os.altsep else (os.sep,)
        is_folder = bool(
            kind
            or os.fspath(path).endswith(separators)
            or not target.suffix
            or HAND_RUN.fullmatch(target.name)
            or ENGINE_RUN.fullmatch(target.name)
        )

    findings = _path_findings(target)
    if nested_run:
        findings.extend(nested_run_findings(target, is_folder=is_folder))
    if outside:
        findings.append(Finding("info", "outside_hub", str(target), "outside hub"))
    elif kind and is_folder:
        findings.extend(_name_findings(target.name, kind, str(target), baseline, from_root, hub))
    elif is_folder and len(target.name) > 40:
        note = f"subfolder name has {len(target.name)} characters"
        findings.append(Finding("info", "long_subfolder_name", str(target), note))
    return findings or [Finding("ok", "ok", str(target), "creation checks passed")]


def check_proposed(
    path, hub, exemptions=None, from_root=None, *, nested_run=False, is_folder=None
) -> list[Finding]:
    hub = _absolute(hub)
    return _proposed(path, hub, _baseline(hub, exemptions), from_root, nested_run, is_folder)


def _excluded(name, parent_name):
    return (
        name.startswith(".")
        or name.casefold() in SKIP_NAMES
        or HAND_RUN.fullmatch(name)
        or (parent_name.casefold() == "_orchestrate" and ENGINE_RUN.fullmatch(name))
        or HOLD.fullmatch(name)
    )


def _protected(relative, kind):
    if not relative.parts:
        return False
    first = Path(relative.parts[0])
    return first == Path("30.OUTPUT") or (kind == "operation" and first == Path("10.INPUT"))


def _description_entry(entry):
    return entry.name == DESCRIPTION and entry.is_file(follow_symlinks=False)


def _staged(root, relative, on_skip):
    directory = root
    for part in ("20.PROCESS", STAGE, *relative.parts):
        directory /= part
        plain = _plain_dir(directory, on_skip)
        if not plain:
            return plain
    with _reading(directory, on_skip), os.scandir(directory) as entries:
        for entry in entries:
            if _description_entry(entry):
                return Path(entry.path)
        return False
    return None


def _empty(path):
    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        while chunk := stream.read(8192):
            if chunk.strip():
                return False
    return True


def _description_findings(root, kind, depth, on_skip):
    if _excluded(root.name, root.parent.name):
        return
    pending = [(root, 0)]
    while pending:
        directory, level = pending.pop()
        children = []
        described = False
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if entry.name == DESCRIPTION:
                        described = _file_entry(entry, on_skip)
                        if described is not False:
                            continue
                    if (
                        level < depth
                        and not _excluded(entry.name, directory.name)
                        and _directory_entry(entry, on_skip)
                    ):
                        children.append(Path(entry.path))
        except OSError:
            on_skip(directory)
            described = None

        pending.extend((child, level + 1) for child in sorted(children, reverse=True))
        if described is None:
            continue
        destination = directory / DESCRIPTION
        if described:
            with _reading(directory, on_skip):
                if _empty(destination):
                    yield Finding("warning", "empty_description", str(destination), "empty description")
        else:
            relative = directory.relative_to(root)
            protected = _protected(relative, kind)
            staged = protected and _staged(root, relative, on_skip)
            if staged is None:
                continue
            if staged:
                with _reading(staged.parent, on_skip):
                    if _empty(staged):
                        yield Finding("warning", "empty_description", str(staged), "empty description")
                    else:
                        yield Finding("awaiting_max", "awaiting_max", str(destination), "staged for the user")
            else:
                note = "missing FOLDER.md"
                if protected:
                    note += f" (stage it in 20.PROCESS/{STAGE}/{relative.as_posix()}/ for the user)"
                yield Finding("warning", "missing_description", str(destination), note)


def _existing_counts(root, nested_run, on_skip):
    over_240 = over_260 = nested = 0
    pending = [root]
    while pending:
        directory = pending.pop()
        # A child directory is inside each run folder in its parent's path.
        inside_two = nested_run and bool(nested_run_findings(directory))
        with _reading(directory, on_skip), os.scandir(directory) as entries:
            for entry in entries:
                is_directory = _directory_entry(entry, on_skip)
                if is_directory:
                    pending.append(Path(entry.path))
                    nested += int(inside_two)
                elif is_directory is False and _file_entry(entry, on_skip):
                    length = len(entry.path)
                    over_240 += length > 240
                    over_260 += length > 260
    note = f"existing (exempt) files_over_240={over_240} files_over_260={over_260}"
    if nested_run:
        note += f" folders_inside_two_runs={nested}"
    return Finding("existing", "existing_paths", str(root), note)


def scan(hub, exemptions=None, depth=1, paths=False, *, nested_run=False) -> list[Finding]:
    if depth < 0:
        raise ValueError("depth must be nonnegative")
    hub = _absolute(hub)
    skipped = {}

    def record_skip(directory):
        directory = Path(directory)
        # Use the group itself when root discovery cannot enumerate its children.
        root = hub.joinpath(*directory.relative_to(hub).parts[:2])
        skipped.setdefault(root, {})[directory] = None

    available = _plain_dir(hub, record_skip)
    if available is False:
        raise ValueError(f"scan requires an existing hub directory: {hub}")
    findings = []
    if available:
        baseline = _baseline(hub, exemptions, record_skip)
        for kind, group in GROUPS.items():
            for root in _directories(hub / group, record_skip):
                findings.extend(_name_findings(root.name, kind, str(root), baseline, scanning=True))
                findings.extend(_description_findings(root, kind, depth, record_skip))
                if paths:
                    findings.append(_existing_counts(root, nested_run, record_skip))
    for root, directories in skipped.items():
        note = f"skipped_directories={len(directories)} first={next(iter(directories))}"
        findings.append(Finding("info", "unreadable", str(root), note))
    return findings


def _print_finding(finding):
    fields = (finding.level, finding.code, finding.path, finding.note)
    print("\t".join(s.replace("\t", r"\t").replace("\r", r"\r").replace("\n", r"\n") for s in fields))


def _layout_entry_exists(path, content):
    if not os.path.lexists(path):
        return False
    if not _linked(path):
        if content is None and path.is_dir():
            return True
        if content is not None and path.is_file():
            with os.scandir(path.parent) as entries:
                if any(_description_entry(e) for e in entries):
                    return True
    raise ValueError(f"incompatible existing layout entry {path}")


def make_data_layout(parent, *, report=_print_finding) -> list[Path]:
    """Create missing layout entries exclusively and report the paths actually created."""
    parent = _absolute(parent)
    if parent.name != "20.PROCESS":
        raise ValueError("data-layout requires an existing folder named 20.PROCESS")
    for ancestor in (*reversed(parent.parents), parent):
        if _linked(ancestor):
            raise ValueError(f"linked layout location {ancestor}")
        kind = GROUP_KIND.get(os.path.normcase(ancestor.parent.name))
        if kind and _protected(parent.relative_to(ancestor), kind):
            raise ValueError(f"protected layout location {parent}")
    if not parent.is_dir():
        raise ValueError(f"missing layout parent {parent}")

    missing = []
    for branch, branch_purpose in (
        ("Static", "Analysis on saved extracts."),
        ("Connected", "Analysis on live connections."),
    ):
        base = parent / branch
        for directory, purpose, key_paths in (
            (base, branch_purpose, "`Sandbox/`, `Live/`"),
            (base / "Sandbox", "Trials and drafts.", "trial files and drafts"),
            (base / "Live", "Only the actual output.", "the actual output only"),
        ):
            description = (
                f"# {directory.relative_to(parent).as_posix()}\n\n"
                f"- Purpose: {purpose}\n"
                "- Status: active\n"
                f"- Key paths: {key_paths}"
            )
            for path, content in ((directory, None), (directory / DESCRIPTION, description)):
                if not _layout_entry_exists(path, content):
                    missing.append((path, content))

    for path, _ in missing:
        for finding in _path_findings(path):
            report(finding)

    created = []
    for path, content in missing:
        if not _plain_dir(path.parent):
            raise ValueError(f"invalid layout directory {path.parent}")
        try:
            if content is None:
                path.mkdir()
            else:
                with path.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(content + "\n")
        except FileExistsError:
            if _layout_entry_exists(path, content):
                continue
            raise
        created.append(path)
        report(Finding("ok", "created", str(path), "created"))
    return created


def _summary(findings):
    return {
        "violations": sum(f.level == "violation" for f in findings),
        "warnings": sum(f.level == "warning" for f in findings),
        "awaiting_max": sum(f.level == "awaiting_max" for f in findings),
        "exempt": sum(f.level in {"exempt", "exempt_lineage"} for f in findings),
        "info": sum(f.level == "info" for f in findings),
    }


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    # Suppress absent options so options following a verb preserve earlier values.
    common = argparse.ArgumentParser(add_help=False, argument_default=argparse.SUPPRESS)
    common.add_argument("--hub", type=Path)
    common.add_argument("--exemptions", type=Path)
    common.add_argument("--depth", type=int)
    common.add_argument("--paths", action="store_true")
    common.add_argument("--format", choices=("text", "json"))
    common.add_argument("--strict", action="store_true")
    common.add_argument("--nested-run", action="store_true",
                        help="warn on proposed nested run folders and count existing ones with --paths")
    common.add_argument("--no-nested-run", action="store_true",
                        help="deprecated: the warning is off by default")
    common.add_argument("--from", dest="from_root", metavar="OLDROOT",
                        help="source root name or path (absolute or relative to --hub)")

    parser = argparse.ArgumentParser(description=__doc__, parents=[common])
    verbs = parser.add_subparsers(dest="command")
    scan_parser = verbs.add_parser("scan", parents=[common], description=SCAN_HELP)
    scan_parser.add_argument("scan_paths", nargs="*", help=argparse.SUPPRESS)
    propose = verbs.add_parser("propose", parents=[common])
    types = propose.add_mutually_exclusive_group()
    types.add_argument("--file", dest="is_folder", action="store_false")
    types.add_argument("--folder", dest="is_folder", action="store_true")
    propose.set_defaults(is_folder=None)
    propose.add_argument("targets", nargs="+", metavar="PATH")
    layout = verbs.add_parser("data-layout", parents=[common])
    layout.add_argument("parent", metavar="PARENT")

    defaults = argparse.Namespace(
        hub=Path.cwd(), exemptions=None, depth=1, paths=False, format="text",
        strict=False, nested_run=False, from_root=None,
    )
    args = parser.parse_args(argv, namespace=defaults)
    if args.command == "scan" and args.scan_paths:
        parser.exit(2, f"check_folder_policy.py: {SCAN_HELP}\n")
    hub = _absolute(args.hub)
    findings = []

    def report(finding):
        findings.append(finding)
        if args.format == "text":
            _print_finding(finding)

    try:
        if args.command == "data-layout":
            make_data_layout(_absolute(args.parent, hub), report=report)
        elif args.command == "propose":
            baseline = _baseline(hub, args.exemptions)
            for target in args.targets:
                for finding in _proposed(
                    target, hub, baseline, args.from_root, args.nested_run, args.is_folder
                ):
                    report(finding)
        else:
            for finding in scan(
                hub, args.exemptions, args.depth, args.paths, nested_run=args.nested_run
            ):
                report(finding)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")

    summary = _summary(findings)
    if args.format == "json":
        print(json.dumps({"findings": [asdict(f) for f in findings], "summary": summary},
                         ensure_ascii=False))
    else:
        print("SUMMARY", *(f"{key}={value}" for key, value in summary.items()))
    return int(bool(summary["violations"] or (args.strict and summary["warnings"])))


if __name__ == "__main__":
    raise SystemExit(main())
