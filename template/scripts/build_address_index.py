import argparse
import json
import os
import re
import sys
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import date as LocalDate
from datetime import datetime
from pathlib import Path
from typing import Literal
from zipfile import BadZipFile

try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter
    from openpyxl.utils.exceptions import InvalidFileException
except ImportError:
    if __name__ != "__main__":
        raise
    Workbook = None


@dataclass(frozen=True)
class Finding:
    level: Literal["error", "warning", "info"]
    code: str
    where: str
    note: str


@dataclass(frozen=True)
class Sheet:
    name: str
    meaning: str
    trigger: str
    columns: tuple[str, ...]


SHEETS = {
    "T": Sheet(
        "T 용어", "term", "At creation. The user maintains the glossary by hand.",
        ("id", "name", "aliases", "synonyms", "meaning_general",
         "meaning_specific", "meaning_mathematical", "note", "source"),
    ),
    "S": Sheet(
        "S sources", "source", "The second document or meeting is cited.",
        ("id", "title", "kind", "location", "date", "note"),
    ),
    "C": Sheet(
        "C 사실", "claim", "At creation. The user requires a facts table.",
        ("id", "statement", "tier", "source", "speaker", "note"),
    ),
    "P": Sheet(
        "P steps", "process step", "A process diagram or step list exists.",
        ("id", "step", "owner", "input", "output", "note"),
    ),
    "H": Sheet(
        "H hypotheses", "hypothesis", "The user states a second hypothesis.",
        ("id", "hypothesis", "status", "tests", "note"),
    ),
    "Q": Sheet(
        "Q tests", "data test", "The first query is saved.",
        ("id", "query", "source", "result", "saved_at", "note"),
    ),
    "D": Sheet(
        "D decisions", "decision", "The user makes a choice that shapes a result.",
        ("id", "decision", "made_by", "date", "affects", "note"),
    ),
}
KIND_PREFIX = {"investigation": "S", "build": "D", "operation": "P"}
TIERS = ("bronze", "silver", "gold", "platinum", "diamond")
STOP_ROWS = {"T": 60, "C": 100}
STOP_NOTE = "stop adding; propose merge, archive or drop"
EXPANSION_ROWS = 25
ADDRESS = re.compile(r"[TSCPHQD]\d{2,}")
REFERENCE = re.compile(rf"({ADDRESS.pattern})(?:@[^,;\s]+)?")
REFERENCE_COLUMNS = ("source", "tests", "affects")


def derive_prefix(root_name: str) -> str:
    operation = re.fullmatch(r"(.+)_[0-9]{8}_v[0-9]+\.[0-9]{2}", root_name)
    if operation:
        return operation[1]
    project = re.fullmatch(r"[0-9]{8}_(.+)", root_name)
    return project[1] if project else root_name


def _is_operation(root: Path) -> bool:
    for parent in root.resolve().parents:
        if parent.name in ("01.PROJECT", "10.OPERATION"):
            return parent.name == "10.OPERATION"
    return False


def _process_dir(root: Path) -> Path:
    process = root / "20.PROCESS"
    if not process.is_dir():
        raise FileNotFoundError(f"Missing 20.PROCESS directory: {process}")
    return process


def _existing(process: Path) -> Path | None:
    matches = sorted(process.glob("*_address_index_v*.xlsx"))
    return next((path for path in matches if path.is_file()), None)


def _refuse_existing(process: Path) -> None:
    existing = _existing(process)
    if existing is not None:
        raise FileExistsError(f"Address index already exists: {existing}")


def _target(root: Path, date: str | None, prefix: str | None) -> tuple[Path, str]:
    stamp = LocalDate.today().strftime("%Y%m%d") if date is None else date
    if not re.fullmatch(r"[0-9]{8}", stamp):
        raise ValueError("Date must have the form YYYYMMDD")
    datetime.strptime(stamp, "%Y%m%d")
    slug = derive_prefix(root.name) if prefix is None else prefix
    if not slug.strip() or re.search(r'[<>:"/\\|?*\x00-\x1f]', slug):
        raise ValueError(f"Invalid filename prefix: {slug!r}")
    return root / "20.PROCESS" / f"{stamp}_{slug}_address_index_v1.xlsx", stamp


@contextmanager
def _staged_write(directory: Path):
    # One staging file serializes changes even when two callers choose different dates.
    staged = directory / ".address_index.write.tmp"
    try:
        stream = staged.open("xb")
    except FileExistsError as exc:
        raise ValueError(f"Address index write already staged at {staged}") from exc
    try:
        stream.close()
        yield staged
    finally:
        staged.unlink(missing_ok=True)


def _create_sheet(book, prefix: str) -> None:
    spec = SHEETS[prefix]
    sheet = book.create_sheet(spec.name)
    sheet.append(spec.columns)
    sheet.freeze_panes = "B2"
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        width = 12 if cell.value == "id" else max(22, len(cell.value) + 4)
        sheet.column_dimensions[cell.column_letter].width = width


def _log(index, name: str, stamp: str, reason: str) -> None:
    index.append((name, stamp, reason))
    # A reason entered on the command line is text even when it starts with "=".
    index.cell(index.max_row, 3).data_type = "s"


def _populate(book, kind: str, stamp: str) -> None:
    index = book.active
    index.title = "index"
    index.append(("prefix", "meaning", "sheet name", "trigger"))
    for prefix, spec in SHEETS.items():
        index.append((prefix, spec.meaning, spec.name, spec.trigger))
    index.append(())
    index.append(("location notation", "S06@r3.25 = source S06 at location r3.25"))
    index.append(("location marker", "@ introduces a location inside a source."))
    index.append(("evidence tiers", *TIERS))
    index.append(("tier rule", "tiers follow the kind of evidence, never the speaker's rank"))
    index.append(("facts table rule", "Only gold and above is written."))
    index.append(("rules", "Numbers are never reused."))
    index.append((None, "Names stay in Korean. Only codes are alphanumeric."))
    index.append((None, "Add a sheet only when its trigger occurs. Log a one-line reason below."))
    index.append((None, "The kind of work triggers its S, D or P sheet at creation."))
    index.append(("size thresholds", f"At {STOP_ROWS['C']} claims or {STOP_ROWS['T']} terms: {STOP_NOTE}."))
    index.append((None, f"At {EXPANSION_ROWS} rows on another data sheet, review its expansion."))
    index.append(())
    index.append(("added sheets",))
    index.append(("sheet", "date", "reason"))
    for header in (index[1], index[index.max_row]):
        for cell in header:
            if cell.value:
                cell.font = Font(bold=True)
    for column, width in {"A": 22, "B": 84, "C": 62, "D": 62, "E": 14, "F": 14}.items():
        index.column_dimensions[column].width = width

    for prefix in ("T", "C", KIND_PREFIX[kind]):
        _create_sheet(book, prefix)
        reason = SHEETS[prefix].trigger if prefix in ("T", "C") else f"Kind of work: {kind}."
        _log(index, SHEETS[prefix].name, stamp, reason)


def init_index(root, kind=None, date=None, prefix=None) -> Path:
    root = Path(root).resolve()
    process = _process_dir(root)
    _refuse_existing(process)
    if kind is None and _is_operation(root):
        kind = "operation"
    if kind not in KIND_PREFIX:
        raise ValueError("Supply --kind investigation, build or operation")
    target, stamp = _target(root, date, prefix)
    with _staged_write(process) as staged:
        _refuse_existing(process)
        with closing(Workbook()) as book:
            _populate(book, kind, stamp)
            book.save(staged)
        # Publish the finished workbook without replacing an existing filename.
        if os.name == "nt":
            staged.rename(target)
        else:
            os.link(staged, target)
    return target


def _one_line(reason: str) -> str:
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("A non-empty reason is required")
    return " ".join(part.strip() for part in reason.splitlines() if part.strip())


def add_sheet(workbook, prefix, reason) -> str:
    reason = _one_line(reason)
    if prefix not in SHEETS:
        raise ValueError(f"Unknown prefix: {prefix}")
    name = SHEETS[prefix].name
    if prefix in ("C", "T"):
        raise ValueError(f"{name} is always present")
    path = Path(workbook).resolve()
    with _staged_write(path.parent) as staged:
        with closing(load_workbook(path)) as book:
            if name in book.sheetnames:
                raise ValueError(f"Sheet already exists: {name}")
            if "index" not in book.sheetnames:
                raise ValueError("Missing index sheet for the added sheets log")
            _create_sheet(book, prefix)
            _log(book["index"], name, LocalDate.today().strftime("%Y%m%d"), reason)
            book.save(staged)
        staged.replace(path)
    return name


def _scan_sheet(sheet, findings, seen, references) -> None:
    rows = sheet.iter_rows(values_only=True)
    header = next(rows, ())
    columns = {name: i for i, name in enumerate(header) if isinstance(name, str)}
    prefix = sheet.title.partition(" ")[0]
    spec = SHEETS.get(prefix)
    if spec and sheet.title == spec.name:
        for name in spec.columns:
            if name not in columns:
                findings.append(Finding("error", "missing_column", sheet.title, name))

    ref_columns = [columns[name] for name in REFERENCE_COLUMNS if name in columns]
    count = 0
    for number, row in enumerate(rows, 2):
        if all(value is None or value == "" for value in row):
            continue
        count += 1

        def where(column):
            return f"{sheet.title}!{get_column_letter(column + 1)}{number}"

        if "id" in columns:
            column = columns["id"]
            item = row[column]
            if not isinstance(item, str) or not ADDRESS.fullmatch(item) or item[0] != prefix:
                findings.append(Finding("error", "bad_id", where(column), f"Invalid id {item!r} for {sheet.title}"))
            if isinstance(item, str) and item:
                if item in seen:
                    findings.append(Finding("error", "duplicate_id", where(column),
                                            f"{item!r} first appears at {seen[item]}"))
                else:
                    seen[item] = where(column)

        if sheet.title == SHEETS["C"].name and "tier" in columns:
            column = columns["tier"]
            if row[column] not in TIERS[2:]:
                findings.append(Finding("error", "bad_tier", where(column),
                                        f"Expected gold, platinum or diamond, got {row[column]!r}"))

        for column in ref_columns:
            if isinstance(row[column], str):
                for token in re.split(r"[,;\s]+", row[column]):
                    match = REFERENCE.fullmatch(token)
                    if match:
                        references.append((match[1], where(column)))

    if sheet.title in (SHEETS["T"].name, SHEETS["C"].name):
        if count >= STOP_ROWS[prefix]:
            findings.append(Finding("warning", "size_stop", sheet.title, STOP_NOTE))
    elif count >= EXPANSION_ROWS:
        findings.append(Finding("info", "expansion_check", sheet.title,
                                f"{count} data rows; review sheet expansion"))


def check_index(workbook) -> list[Finding]:
    findings = []
    seen = {}
    references = []
    with closing(load_workbook(workbook, read_only=True)) as book:
        for name in ("index", SHEETS["T"].name, SHEETS["C"].name):
            if name not in book.sheetnames:
                findings.append(Finding("error", "missing_base_sheet", name, "Required at every size"))
        if not any(SHEETS[p].name in book.sheetnames for p in KIND_PREFIX.values()):
            findings.append(Finding("error", "missing_base_sheet", "workbook",
                                    "Expected at least one of S sources, D decisions or P steps"))
        for sheet in book.worksheets:
            if sheet.title != "index":
                _scan_sheet(sheet, findings, seen, references)
    for address, where in references:
        if address not in seen:
            findings.append(Finding("error", "unresolved_reference", where, address))
    return findings


def backfill(root, kind=None, date=None, dry_run=False) -> tuple[str, Path | None]:
    root = Path(root).resolve()
    process = _process_dir(root)
    existing = _existing(process)
    if existing is not None:
        return "exists", existing
    if kind is None:
        kind = "operation" if _is_operation(root) else "investigation"
    if kind not in KIND_PREFIX:
        raise ValueError(f"Unknown kind: {kind}")
    if dry_run:
        target, _ = _target(root, date, None)
        return "dry-run", target
    try:
        return "created", init_index(root, kind=kind, date=date)
    except FileExistsError:
        existing = _existing(process)
        if existing is None:
            raise
        return "exists", existing


def _print_findings(findings, output_format: str) -> int:
    counts = Counter(f.level for f in findings)
    summary = {"errors": counts["error"], "warnings": counts["warning"], "info": counts["info"]}
    if output_format == "json":
        print(json.dumps({"findings": [asdict(f) for f in findings], "summary": summary},
                         ensure_ascii=False))
    else:
        for f in findings:
            print(f"{f.level.upper()} {f.code} {f.where} {f.note}")
        print("SUMMARY errors={errors} warnings={warnings} info={info}".format(**summary))
    return int(summary["errors"] > 0)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build and check a folder's address index.")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    fill = commands.add_parser("backfill")
    for command in (init, fill):
        command.add_argument("root", type=Path)
        command.add_argument("--kind", choices=KIND_PREFIX)
        command.add_argument("--date", metavar="YYYYMMDD")
    init.add_argument("--prefix")
    fill.add_argument("--dry-run", action="store_true")
    add = commands.add_parser("add-sheet")
    add.add_argument("workbook", type=Path)
    add.add_argument("--prefix", required=True, choices=("S", "C", "P", "H", "Q", "D"))
    add.add_argument("--reason", required=True)
    check = commands.add_parser("check")
    check.add_argument("workbook", type=Path)
    check.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)

    if Workbook is None:
        print(
            "build_address_index.py needs the Python package openpyxl, which this Python cannot import: "
            "run it with a Python environment that has openpyxl (for example one of the hub's python_envs), "
            'or install it with "python -m pip install openpyxl".',
            file=sys.stderr,
        )
        return 3

    try:
        if args.command == "init":
            print(init_index(args.root, args.kind, args.date, args.prefix))
        elif args.command == "add-sheet":
            name = add_sheet(args.workbook, args.prefix, args.reason)
            print(f"added sheet {name}: {_one_line(args.reason)}")
        elif args.command == "check":
            return _print_findings(check_index(args.workbook), args.format)
        else:
            status, path = backfill(args.root, args.kind, args.date, args.dry_run)
            message = "dry-run: would create" if status == "dry-run" else status
            defaulted = status != "exists" and args.kind is None and not _is_operation(args.root)
            print(f"{message} {path}" + (" (default kind: investigation)" if defaulted else ""))
    except (OSError, ValueError, BadZipFile, InvalidFileException) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
