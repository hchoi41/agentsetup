"""Deterministic fake seat for engine tests. Reads the prompt on stdin, answers by role.

Scenario (JSON file in $TIKITAKA_FAKE_SCENARIO) keys:
  review_rounds_with_issue: int (default 1) - reviewers raise an issue through this version
  bad_review: bool                          - reviewers return garbage
  review_overrides: {version: fields}       - replace fields in reviews of that version
  disagree: [decision types]                - judge disagrees on these
  mismatch_agreement: decision type         - judge answers a different proposed action
  qa_fail_first: bool                       - first QA call fails Q1 with a real finding
  qa_findings: {function ID: kind}          - report these failures with distinct notes
  qa_omit_kind_first: bool                  - omit kind from the first call's failures
  qa_accept: bool                           - judge's answer to the optional fix (default true)
  sleep: seconds                            - sleep before answering
  env_dump: path                            - append the env var names seen
  builder_decisions: JSON value             - append a DECISIONS block on builder_decision_build
  builder_decision_build: int (default 1)   - build that returns the scripted decisions
  judge_decisions: JSON value               - add decisions to the first run-wide verdict
  rulings_by_round: {"10": [rulings]}       - add seat_rulings at the specified run-wide round
  source_reply: object or string            - source-check reply, or literal invalid text
Only the serial builder and QA calls update the state file.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

prompt = sys.stdin.read()
sc_path = os.environ.get("TIKITAKA_FAKE_SCENARIO", "")
sc = json.loads(Path(sc_path).read_text(encoding="utf-8")) if sc_path else {}
state_path = Path(sc_path + ".state.json") if sc_path else None
state = json.loads(state_path.read_text(encoding="utf-8")) if state_path and state_path.exists() else {"builds": 0, "qa": 0}
if sc.get("env_dump"):
    with open(sc["env_dump"], "a", encoding="utf-8") as f:
        f.write(json.dumps(sorted(os.environ)) + "\n")
if sc.get("sleep"):
    time.sleep(sc["sleep"])
head = prompt.splitlines()[0] if prompt else ""


def out(result):
    print(json.dumps({"result": result, "usage": {"input_tokens": len(prompt) // 4, "output_tokens": 50}}))


def fence(d):
    return "```json\n" + json.dumps(d) + "\n```"


def count(key):
    state[key] += 1
    if state_path:
        state_path.write_text(json.dumps(state), encoding="utf-8")
    return state[key]


if "BUILDER" in head:
    build = count("builds")
    text = (f"<<<ARTIFACT\n# Artifact\n```sh\nrun me\n```\nFUNCTION-ALPHA is present and documented in full here.\n"
            f"TAIL-AFTER-CODE-BLOCK\nbuild {build}\nARTIFACT>>>\n<<<CHANGES\ninitial build\nCHANGES>>>")
    if build == sc.get("builder_decision_build", 1) and "builder_decisions" in sc:
        text += "\n<<<DECISIONS\n" + json.dumps(sc["builder_decisions"]) + "\nDECISIONS>>>"
    out(text)
elif "SOURCE CHECKER" in head:
    reply = sc.get("source_reply", "no scripted source check")
    out(fence(reply) if isinstance(reply, dict) else reply)
elif "ACCURACY REVIEWER" in head or "COLD REVIEWER" in head:
    if sc.get("bad_review"):
        out("not json at all")
    else:
        pref = re.search(r"Ids: prefix (\S+?-)\s", prompt).group(1)
        role = re.search(r'"role": "([a-z_0-9]+)"', prompt).group(1)
        seat = re.search(r'"seat": "([^"]+)"', prompt).group(1)
        version = re.search(r'"artifact_version": "(v\d+)"', prompt)[1]
        issues = []
        if int(version[1:]) <= sc.get("review_rounds_with_issue", 1):
            issues = [{"id": pref + "1", "location": "s1", "problem": "p", "evidence": "e", "fix": "f",
                       "severity": "major", "fixable_in_loop": True}]
        out(fence({"role": role, "seat": seat, "model": "fake", "artifact_version": version,
                   "verdict": "revise" if issues else "approve", "issues": issues,
                   **sc.get("review_overrides", {}).get(version, {})}))
elif "JUDGE in a tikitaka loop" in head:
    rev = prompt.split("===== REVIEWS (gate-validated) =====")[1].split("=====")[0]
    ids = re.findall(r'"id": "([AC]-[^"]+)"', rev)
    verdict = {"artifact_version": "v", "plan_assessment": "ok", "process_assessment": "ok", "output_assessment": "ok",
               "items": [{"id": i, "decision": "improve", "reason": "valid"} for i in ids],
               "judge_items": [], "improvements": [f"[{', '.join(ids)}] fix it"] if ids else [],
               "improvement_necessary": "yes" if ids else "no"}
    rnd = re.search(r"^Run-wide round: (\d+)\.", prompt, re.M)
    if rnd and rnd[1] in sc.get("rulings_by_round", {}):
        verdict["seat_rulings"] = sc["rulings_by_round"][rnd[1]]
    if rnd and rnd[1] == "1" and "judge_decisions" in sc:
        verdict["decisions"] = sc["judge_decisions"]
    out(fence(verdict))
elif "proposes a major decision of type" in head:
    reply, _ = json.JSONDecoder().raw_decode(prompt[prompt.index("{"):])
    agree = reply["type"] not in sc.get("disagree", [])
    if reply["type"] == sc.get("mismatch_agreement"):
        reply["proposal"]["action"] = "unrelated action"
    reply.update(model="fake", agree=agree, reasons="fine" if agree else "no")
    out(fence(reply))
elif head.startswith("You are QA/QC"):
    qa_call = count("qa")
    failures = dict(sc.get("qa_findings", {}))
    if sc.get("qa_fail_first") and qa_call == 1:
        failures.setdefault("Q1", "real")
    rows = []
    for fid in re.findall(r"^(Q\d+)\. ", prompt, re.M):
        row = {"id": fid, "result": "pass", "note": "", "evidence": "FUNCTION-ALPHA is present and documented in full here."}
        if fid in failures:
            row.update(result="fail", evidence="", note=f"QC note for {fid}")
            if not (qa_call == 1 and sc.get("qa_omit_kind_first")):
                row["kind"] = failures[fid]
        rows.append(row)
    seat = re.search(r'"seat": "([^"]+)"', prompt)[1]
    version = re.search(r'"artifact_version": "(v\d+)"', prompt)[1]
    out(fence({"role": "qa_qc", "seat": seat, "artifact_version": version, "results": rows}))
elif "A bounded fix" in head:
    accept = sc.get("qa_accept", True)
    out(fence({"accept": accept, "reasons": "accepted within scope" if accept else "outside scope", "model": "fake"}))
elif "AUDITOR" in head:
    out("# Audit\n\nFake audit with evidence links: verdicts/, reviews/.")
else:
    out("ok: " + head[:60])
