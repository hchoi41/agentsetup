"""Deterministic fake seat for engine tests. Reads the prompt on stdin, answers by role.
Scenario (JSON file in $TIKITAKA_FAKE_SCENARIO) keys:
  review_rounds_with_issue: int (default 1) - reviewers raise an issue through this version
  bad_review: bool                          - reviewers return garbage
  disagree: [decision types]                - judge disagrees on these
  qa_fail_first: bool                       - first QA run fails Q1
  sleep: seconds                            - sleep before answering
  env_dump: path                            - append the env var names seen
  builder_decisions: JSON value             - append a DECISIONS block to the first build
  judge_decisions: JSON value               - add decisions to the first run-wide verdict
  rulings_by_round: {"10": [rulings]}       - add seat_rulings at the specified run-wide round
  source_reply: object or string            - source-check reply, or literal invalid text
Only the serial builder and QA calls update the state file."""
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
    if build == 1 and "builder_decisions" in sc:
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
        version = re.search(r'"artifact_version": "v(\d+)"', prompt)
        issues = []
        if int(version.group(1)) <= sc.get("review_rounds_with_issue", 1):
            issues = [{"id": pref + "1", "location": "s1", "problem": "p", "evidence": "e", "fix": "f",
                       "severity": "major", "fixable_in_loop": True}]
        out(fence({"role": role, "seat": seat, "model": "fake", "artifact_version": "v" + version.group(1),
                   "verdict": "revise" if issues else "approve", "issues": issues}))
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
    t = re.search(r"type '([a-z_]+)'", head).group(1)
    agree = t not in sc.get("disagree", [])
    out(fence({"type": t, "proposal": {"by": "orchestrator", "action": "a", "reasons": "r"}, "role": "judge", "model": "fake",
               "agree": agree, "reasons": "fine" if agree else "no"}))
elif head.startswith("You are QA/QC"):
    qa_call = count("qa")
    n = len(re.findall(r"^Q\d+\. ", prompt, re.M))
    fail_first = sc.get("qa_fail_first") and qa_call == 1
    res = [{"id": f"Q{i + 1}", "result": "fail" if (fail_first and i == 0) else "pass",
            "evidence": "FUNCTION-ALPHA is present and documented in full here.", "note": ""} for i in range(n)]
    out(fence({"role": "qa_qc", "seat": "x", "artifact_version": "v", "results": res}))
elif "A bounded fix" in head:
    out(fence({"accept": True, "reasons": "ok", "model": "fake"}))
elif "AUDITOR" in head:
    out("# Audit\n\nFake audit with evidence links: verdicts/, reviews/.")
else:
    out("ok: " + head[:60])
