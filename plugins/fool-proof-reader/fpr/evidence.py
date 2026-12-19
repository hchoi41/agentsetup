"""Read only the named snapshots. Preserve declared lineage and actual byte identity."""
import csv
import io
import os
import re
import stat
from graphlib import CycleError, TopologicalSorter
from importlib.resources import files
from pathlib import Path
from unicodedata import normalize

from .compute import digest, number
from .io import dump, field, require, valid_keys
from .rules import _Gap, _key, _known

MAX_CASE = 1024 * 1024
MAX_FILE = 8 * MAX_CASE
MAX_TOTAL = 32 * MAX_CASE
TYPES = {"ledger", "roster", "events", "rule", "report", "note"}
STANDING = {"primary", "copy", "claim", "unconfirmed"}
BOUNDARY = ("scope", "purpose", "population", "period_from", "as_of")


def token(obj, key):
    value = field(obj, key)
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]{0,47}", value), "Use a short stable ID for " + key)
    return value


def phrase(obj, key):
    value = field(obj, key)
    require(value.isprintable() and len(value) <= 1600, "Use one clear line for " + key)
    return value


def hexpin(pin):
    require(isinstance(pin, str) and re.fullmatch("[A-Fa-f0-9]{64}", pin),
            "Supply a 64-character SHA-256 digest")
    return pin.lower()


def basename(name):
    # Treat every name as one portable filename. Never traverse an input path.
    require(isinstance(name, str) and name, "Supply a local evidence filename")
    n = normalize("NFKC", name)
    require(name == n and len(name) <= 150 and name == name.strip() and name[0].isalnum()
            and all(x.isalnum() or x in " _-." for x in name)
            and Path(name).suffix.lower() in {".json", ".csv", ".md", ".txt"}
            and not re.fullmatch(r"(?i)CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", name.split(".")[0].strip()),
            "Use a single local CSV, JSON, Markdown or text filename")
    return name


def local_path(path):
    """Use the local lexical path. Never resolve a link and then check its target."""
    raw = os.fspath(path)
    require(not raw.startswith(("//", "\\\\")), "Use a local review directory")
    p = Path(os.path.abspath(raw))
    if os.name == "nt":
        # UNC, device paths, mapped network volumes and alternate data streams are out of scope.
        require(bool(re.fullmatch(r"[A-Za-z]:", p.drive)) and ":" not in str(p)[2:],
                "Use an ordinary local drive path")
        import ctypes
        kind = ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(p.anchor))
        require(kind in (2, 3, 6), "Use a local drive for review files")
    for parent in reversed(p.parents):
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
                and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                "Use a local directory without linked parents")
    return p


def local_bytes(path, limit):
    path = local_path(path)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not path.is_symlink()
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "Use a local regular file without links")
    require(info.st_size <= limit, "Snapshot exceeds the local review size limit")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, "Oversized snapshot")
    return data


def case_reader(path):
    # The operator chooses the case path. Evidence filenames are confined to its folder.
    p = local_path(path)
    require(p.suffix.lower() == ".json", "Select a reviewed case JSON file")
    raw = local_bytes(p, MAX_CASE)
    root = local_path(p).parent

    def read(name):
        child = root / basename(name)
        require(child.name.casefold() != p.name.casefold(), "A case file cannot serve as its own evidence")
        return local_bytes(child, MAX_FILE)

    return raw, read


def packaged(name):
    return files("fpr").joinpath("examples", "cases", basename(name)).read_bytes()


def _declarations(entries):
    require(type(entries) is dict and 0 < len(entries) <= 64, "List between one and 64 evidence sources")
    names, graph = set(), {}
    for key, row in entries.items():
        token({"source": key}, "source")
        valid_keys(row, ["kind", "standing", "locator", "origin"], ["parents", "file", "sha256", "cost", "coverage"])
        if "coverage" in row:
            valid_keys(row["coverage"], [], BOUNDARY)
            for k in row["coverage"]:
                phrase(row["coverage"], k)
        kind, standing = phrase(row, "kind"), phrase(row, "standing")
        require(kind in TYPES and standing in STANDING, "Unknown evidence role or standing for " + key)
        phrase(row, "locator")
        phrase(row, "origin")
        require(row.get("cost") is None or type(row["cost"]) is int and 0 <= row["cost"] <= 10**9,
                "Use non-negative whole retrieval minutes for " + key)
        parents = row.get("parents", [])
        require(isinstance(parents, list) and all(isinstance(k, str) and k in entries for k in parents)
                and len(set(parents)) == len(parents), "Check the parents of " + key)
        require((standing == "copy") == bool(parents), "Only copies list parents and every copy needs one")
        require((kind == "report") == (standing == "claim"), "Separate publication from underlying evidence")
        graph[key] = parents
        require(("sha256" in row) == ("file" in row), "Bind both the source file and its digest for " + key)
        if "file" in row:
            filename = basename(field(row, "file")).casefold()
            require(filename not in names, "Declare each snapshot file once and reuse its source ID")
            names.add(filename)
            hexpin(row["sha256"])
    try:
        return tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise ValueError("Circular source lineage. " + " -> ".join(exc.args[1])) from exc


def _tabular(data):
    """Conservative identity check even when the CSV has been sorted or reformatted."""
    try:
        stream = io.StringIO(data.decode("utf-8-sig"), newline="")
        reader = csv.reader(stream, strict=True)
        columns = next(reader)
        if not 1 <= len(columns) <= 24 or len(set(columns)) != len(columns):
            return None
        signatures = []
        for i, row in enumerate(reader):
            if len(row) != len(columns) or i >= 10000:
                return None
            record = dict(zip(columns, row))
            for k in ("amount", "limit", "value"):
                if k in record:
                    record[k] = str(number(record[k]))
            signatures.append(digest(dump(record).encode("utf-8")))
        return "table:" + digest(dump([sorted(columns), sorted(signatures)]).encode("utf-8"))
    except (ValueError, csv.Error, StopIteration):
        # Invalid structures are diagnosed at the actual check, never executed here.
        return None


def _unconfirmed(row):
    try:
        for k in ("origin", "locator"):
            _known(row, k)
    except (_Gap, ValueError):
        return True
    return row["standing"] == "unconfirmed"


class Evidence:
    """One immutable-in-use snapshot per source ID. Report only provenance and diagnostics."""
    def __init__(self, entries, claim_origin, read, case):
        self.records, self.raw, self.traces = {}, {}, {}
        self.separately_confirmed = {}
        self.unresolved_pairs = set()
        self.independence_relied_on = set()
        for proof in case["basis"].get("independence", []):
            pair = frozenset(proof["sources"])
            if case["basis"]["confirmed"] and _key(case["basis"]["origin"]) != _key(claim_origin):
                self.separately_confirmed[pair] = proof["reference"]
        total = 0
        for key in _declarations(entries):
            row = entries[key]
            parents = [self.records[p] for p in row.get("parents", [])]
            status, reason, missing, data = "READY", "Snapshot agrees with the recorded digest", set(), None
            identity = _key(row["origin"])
            self.traces[key] = {"origin:" + identity}
            for p in row.get("parents", []):
                self.traces[key].update(self.traces[p])
            item = {"id": key, **row}
            gaps = [k for k in BOUNDARY if row.get("coverage", {}).get(k) != case[k]]
            item["coverage_gaps"] = gaps
            if "file" not in row:
                status, reason = "MISSING", "Obtain the named record and have its snapshot checked"
                missing.add(key)
            else:
                try:
                    data = read(row["file"])
                except OSError:
                    status, reason = "DAMAGED", "A recorded snapshot is missing or unreadable. Reconcile the change"
                if data is not None:
                    total += len(data)
                    require(len(data) <= MAX_FILE and total <= MAX_TOTAL, "Reduce the volume of case evidence")
                    item["observed_sha256"] = digest(data)
                    self.traces[key].add("data:" + item["observed_sha256"])
                    if row["kind"] in {"ledger", "events", "roster", "report"}:
                        table = _tabular(data)
                        if table:
                            self.traces[key].add(table)
                            item["table_sha256"] = table[6:]
                    if not data or digest(data) != hexpin(row["sha256"]):
                        status, reason = "DAMAGED", "Empty or changed snapshot. Reconcile it before relying on it"
            if status != "DAMAGED":
                if any(p["status"] == "DAMAGED" for p in parents):
                    status, reason = "DAMAGED", "Reconcile the changed parent snapshot"
                elif gaps and "file" in row:
                    status, reason = "UNSUPPORTED", "Confirm or reconcile evidence coverage for " + ", ".join(gaps)
                elif _unconfirmed(row):
                    status, reason = "UNSUPPORTED", "Confirm the origin and authority of the record"
                elif (row["standing"] != "claim" and identity == _key(claim_origin)) or any(
                        p["standing"] == "claim" or p["status"] == "UNSUPPORTED" for p in parents):
                    status, reason = "UNSUPPORTED", "Obtain an independent original. The declared lineage does not support proof"
                elif any(p["status"] == "MISSING" for p in parents):
                    missing.update(x for p in parents for x in p["missing"])
                    status, reason = "MISSING", "Obtain the original records for this copy"
            if status == "READY":
                self.raw[key] = data
            item.update(status=status, reason=reason, missing=sorted(missing))
            self.records[key] = item

        publications = {entry for key, item in self.records.items() if item["standing"] == "claim"
                        for entry in self.traces[key] if entry.startswith(("data:", "table:"))}
        for key, item in self.records.items():
            if item["standing"] != "claim" and item["status"] == "READY" and self.traces[key] & publications:
                item.update(status="UNSUPPORTED", reason="A published snapshot cannot corroborate itself")
                self.raw.pop(key, None)

    def sources(self, keys):
        return [self.records[k] for k in keys]

    def separate(self, left, right):
        common = self.traces[left] & self.traces[right]
        if not common:
            return True
        if any(v.startswith("origin:") for v in common):
            return False
        pair = frozenset((left, right))
        if pair in self.separately_confirmed and all(self.records[k]["standing"] == "primary" for k in pair):
            self.independence_relied_on.add(tuple(sorted(pair)))
            return True
        self.unresolved_pairs.add(tuple(sorted(pair)))
        return False
