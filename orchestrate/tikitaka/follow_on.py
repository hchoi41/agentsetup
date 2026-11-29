"""Read the predecessor's recorded state without opening any of its files for writing."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .runlog import read_list


class FollowOnError(ValueError):
    pass


def check_destination(directory: Path, predecessor: Path):
    dest, prior = directory.resolve(), predecessor.resolve()
    if dest.is_relative_to(prior) or prior.is_relative_to(dest):
        raise FollowOnError("follow-on and predecessor require separate, non-overlapping run directories")
    if dest.exists() and any(p.name != "run.lock" for p in dest.iterdir()):
        raise FollowOnError(f"follow-on requires a fresh run directory: {dest}")


def _object(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise FollowOnError(f"{path}: expected a JSON object")
    return data


def read(predecessor: Path, *, preserve_artifact_newlines=False):
    prior = predecessor.resolve()
    if (prior / "run.lock").exists():
        raise FollowOnError(f"predecessor still holds run.lock: {prior}")
    digest_path = prior / "audit_digest.json"
    escalation = prior / "ESCALATION.md"
    if not digest_path.is_file() and not escalation.is_file():
        raise FollowOnError(f"no completed run record in {prior}")
    digest = _object(digest_path) if digest_path.exists() else {}
    reason = ""
    if escalation.exists():
        failure = re.search(r"^\*\*Failure:\*\*[ \t]*(.*)$", escalation.read_text(encoding="utf-8"), re.M)
        if not failure:
            raise FollowOnError(f"no failure line in {escalation}")
        reason = failure[1].strip()

    versions = []
    for path in (prior / "artifacts").glob("v*_*"):
        m = re.fullmatch(r"v([0-9]+)_.+", path.name)
        if m and path.is_file():
            versions.append((int(m[1]), path))
    version, artifact = max(versions, default=(0, None))
    if digest.get("final_version") and digest["final_version"] != f"v{version}":
        raise FollowOnError("predecessor's final artifact does not match its audit digest")
    text = None
    if artifact is not None:
        if preserve_artifact_newlines:
            # An empty builder installs this snapshot as v1 byte for byte.
            text = artifact.read_bytes().decode("utf-8")
        else:
            text = artifact.read_text(encoding="utf-8")

    # Only accepted milestone verdicts carry work lists. QA fix acceptance has a different schema.
    verdicts = []
    for path in (prior / "verdicts").glob("m*_r*_judge.json"):
        m = re.fullmatch(r"m([0-9]+)_r([0-9]+)_judge\.json", path.name)
        if m:
            verdicts.append((int(m[1]), int(m[2]), path))
    if verdicts:
        latest = _object(max(verdicts)[2])
    else:
        latest = (digest.get("verdicts") or [{}])[-1]
    improvements = latest["improvements"] if latest else []
    if not isinstance(improvements, list) or not all(isinstance(item, str) for item in improvements):
        raise FollowOnError("predecessor's verdict has an invalid improvements list")
    decisions = read_list(prior / "decisions.json")
    rulings = read_list(prior / "seat_rulings.json")
    roles = _object(prior / "roles_resolved.json")["roles"] if rulings else {}
    manifest = {
        "predecessor": str(prior), "predecessor_status": digest.get("status", "escalated"), "reason": reason,
        "carried": {"artifact_version": f"v{version}" if artifact else None,
                    "artifact": str(artifact) if artifact else None, "improvements": improvements,
                    "issue_ups": read_list(prior / "issue_ups.json"), "seat_rulings": rulings,
                    "decisions_n": len(decisions)},
    }
    return manifest, text, decisions, roles


def _assignments(row):
    if row:
        yield row
        if row.get("replacement"):
            yield row["replacement"]


def _identity(row):
    target = row.get("script") if row["cli"] == "fake" else row.get("profile_path") or row.get("profile")
    return row["cli"], row["model"], target


def check_reassignment(rulings, previous_roles, current_roles):
    for ruling in rulings:
        name, seat = ruling["role"], ruling["seat"]
        old = next((r for r in _assignments(previous_roles.get(name)) if r["seat"] == seat), None)
        if old is None:
            raise FollowOnError(f"predecessor has no assignment for ruled seat {seat} ({name})")
        if any(_identity(candidate) == _identity(old) for candidate in _assignments(current_roles.get(name))):
            raise FollowOnError(f"unsuitable seat {seat} is assigned again for {name} with the same cli, model and profile or script")
