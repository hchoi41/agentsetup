"""Verify the files actually supplied to the reviewer against a separate export receipt."""
import hashlib
import stat
from pathlib import Path

from .compute import digest
from .evidence import hexpin, local_bytes, local_path
from .io import dump, parse, require, valid_keys

MEMBERS = {"review.txt", "decision.json", "predicates.csv", "operations.csv", "members.csv", "recheck.R"}
RECEIPT = "receipt.json"
FORMAT = "fpr-export-1"
LIMIT = ("Checks file identity only. The original finding, source authority and approval status are separate. "
         "Unlisted files are outside this receipt.")


def manifest(documents):
    valid_keys(documents, MEMBERS, ["review.xlsx"])
    entry = {name: digest(raw) for name, raw in documents.items()}
    return (dump({"format": FORMAT, "files": entry}, pretty=True) + "\n").encode("utf8")


def _hash(path):
    path = local_path(path)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not path.is_symlink()
            and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "Use a regular file in the export folder")
    with path.open("rb") as raw:
        return hashlib.file_digest(raw, "sha256").hexdigest()


def inspect(directory, pin):
    base = Path(directory)
    result = {"integrity": "UNCONFIRMED", "changed": [], "unavailable": [], "checked": [],
              "limit": LIMIT}
    raw = local_bytes(base / RECEIPT, 8192)
    result["receipt_sha256"] = digest(raw)
    if pin is None:
        return dict(result, next="Obtain the original export digest separately. No report files were opened.")
    if hexpin(pin) != digest(raw):
        return dict(result, integrity="RECEIPT CHANGED",
                    next="Reconcile the changed receipt. No report files were opened.")
    body = parse(raw.decode("utf8"))
    valid_keys(body, ["format", "files"])
    require(body["format"] == FORMAT, "Unrecognized export receipt")
    valid_keys(body["files"], MEMBERS, ["review.xlsx"])
    # Validate all names and digests before opening any named file.
    expected = {k: hexpin(v) for k, v in body["files"].items()}
    for name, wanted in sorted(expected.items()):
        try:
            got = _hash(base / name)
        except (OSError, ValueError):
            result["unavailable"].append(name)
            continue
        result["checked"].append(name)
        if got != wanted:
            result["changed"].append(name)
    if result["changed"] or result["unavailable"]:
        return dict(result, integrity="DIFFERENT",
                    next="Recreate the export from the original reviewed records and compare the listed files.")
    return dict(result, integrity="INTACT", next="Read the finding and any open conditions in review.txt.")


def run(args):
    answer = inspect(args.folder, args.pin)
    print(dump(answer, pretty=True))
    return {"INTACT": 0, "UNCONFIRMED": 2}.get(answer["integrity"], 1)
