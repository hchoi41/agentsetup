"""Run directory and code-appended records (charter §8)."""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from threading import RLock

CONDUCTOR_DECISION = "the conductor decides or takes it to the user; then start a follow-on run"
REASSIGNMENT = "the user reassigns the seat (amends the preset or job input) or ends the job; then start a follow-on run"

_PROCESS_LOCK = RLock()


def append_process_event(directory: Path, text: str, *, stamp=None):
    """Serialize process lines from seat adapters and the engine's parallel reviewers."""
    if stamp is None:
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
    with _PROCESS_LOCK, (directory / "process.md").open("a", encoding="utf-8") as f:
        f.write(f"- {stamp} {text}\n")


def read_list(path: Path) -> list:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{path}: expected a JSON list")
    return value


def append_records(path: Path, records: list):
    """The caller owns the run lock. Replace the list only after the new contents are complete."""
    rows = read_list(path) + records
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def decision_line(entry: dict) -> str:
    checked = ", ".join(f"{c['what']} @ {c.get('where') or '(unspecified)'}" for c in entry["checks"])
    text = (f"decision {entry['id']} by {entry['by']}: seat route {entry['route']}, "
            f"code route {entry['code_route']}, defect {entry['defect'] or 'none'}; checked: {checked or 'none'}")
    return " ".join(text.splitlines())


def record_decision(directory, record, routing, *, milestone=None, rnd=0):
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    entry = {**record, **routing, "milestone": milestone, "round": rnd, "t": stamp}
    append_records(directory / "decisions.json", [entry])
    # A hand conductor's existing record may end in the middle of a line.
    with _PROCESS_LOCK, (directory / "process.md").open("a+b") as f:
        if f.tell():
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                f.write(b"\n")
        f.write(f"- {stamp} {decision_line(entry)}\n".encode("utf-8"))
    return entry


def decision_issue(entry):
    return {**entry, "kind": "issue_up", "seat_reason": entry["reason"],
            "reason": f"issue up: {entry['matter']}", "decision_needed": CONDUCTOR_DECISION}


class RunLog:
    def __init__(self, run_dir: Path):
        self.dir = run_dir
        for sub in ("artifacts", "reviews", "verdicts", "agreements", "consultations"):
            (run_dir / sub).mkdir(parents=True, exist_ok=True)
        self.tokens: list = []
        self.cutoffs: list = []
        self.events: list = []
        self._lock = RLock()
        self._agreement_seq: dict = {}
        self._consult_n = 0
        (run_dir / "process.md").write_text("# Process record (appended by code)\n\n", encoding="utf-8")
        for filename in ("issue_ups.json", "decisions.json", "seat_rulings.json"):
            if not (run_dir / filename).exists():
                self.write_json(filename, [])

    @staticmethod
    def now() -> str:
        return time.strftime("%Y-%m-%dT%H:%M:%S")

    def event(self, text: str, **data):
        with self._lock:
            stamp = self.now()
            self.events.append({"t": stamp, "text": text, **data})
            append_process_event(self.dir, text, stamp=stamp)

    def narrative(self, text: str):
        with self._lock, _PROCESS_LOCK, open(self.dir / "process.md", "a", encoding="utf-8") as f:
            f.write(f"\n## Orchestrator narrative\n{text}\n\n")

    def write_json(self, rel: str, obj):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
        return p

    def issue_up(self, reason: str, decision_needed: str, milestone, rnd, *, entries=None):
        with self._lock:
            if entries is None:
                entries = [{"t": self.now(), "kind": "blocked" if reason.startswith("blocked:") else "escalation",
                            "reason": reason, "decision_needed": decision_needed, "milestone": milestone, "round": rnd}]
            append_records(self.dir / "issue_ups.json", entries)
            detail = "\n".join(e["why"] for e in entries if e.get("why"))
            (self.dir / "ESCALATION.md").write_text(
                f"# Escalation\n\n**Failure:** {reason}\n\n**What was tried:** see process.md\n{detail}\n"
                f"**Decision needed:** {decision_needed}\n", encoding="utf-8")
            self.log_escalation(reason)

    def log_escalation(self, reason):
        self.event(f"ESCALATED: {reason}")

    def add_tokens(self, role: str, seat: str, milestone: str, rnd, n: int, usage: dict | None = None):
        rec = {"role": role, "seat": seat, "milestone": milestone, "round": rnd, "tokens": n}
        if usage:
            rec["usage"] = usage
        with self._lock:
            self.tokens.append(rec)
            self.write_json("tokens.json", self.tokens)

    def total_tokens(self) -> int:
        with self._lock:
            return sum(t["tokens"] for t in self.tokens)

    def add_cutoff(self, role: str, seat: str, reason: str, trigger: str):
        with self._lock:
            self.cutoffs.append({"role": role, "seat": seat, "reason": reason, "trigger": trigger})
            self.write_json("cutoffs.json", self.cutoffs)
            self.event(f"CUT-OFF {role}/{seat}: {reason} (trigger: {trigger}); output marked incomplete")

    def add_agreement(self, rec: dict, key: str) -> dict:
        seq = self._agreement_seq.get(key, 0) + 1
        self._agreement_seq[key] = seq
        rec = {**rec, "seq": seq, "timestamp": self.now()}
        self.write_json(f"agreements/{key}_seq{seq}.json", rec)
        return rec

    def latest_agreement(self, key: str) -> dict | None:
        seq = self._agreement_seq.get(key)
        if not seq:
            return None
        return json.loads((self.dir / "agreements" / f"{key}_seq{seq}.json").read_text(encoding="utf-8"))

    def gate_passed(self, key: str) -> bool:
        a = self.latest_agreement(key)
        return bool(a and a.get("agree") is True and (a.get("proposal") or {}).get("by") == "orchestrator")

    def add_consultation(self, step: str, question: str, answer: str, model: str):
        self._consult_n += 1
        self.write_json(f"consultations/{self._consult_n}.json",
                        {"step": step, "question": question, "answer": answer, "model": model, "timestamp": self.now()})
