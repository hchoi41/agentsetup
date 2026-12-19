"""Local step checks, repeatability and scoped failure records."""
from copy import deepcopy
from hashlib import sha256

from .io import dump, field, json_only, require, valid_keys


def _same(x, y):
    # Canonical JSON keeps true, 1, 1.0 and "1" distinct.
    return dump(x) == dump(y)


def _unknown(x):
    if x is None:
        return True
    if type(x) is list:
        return any(map(_unknown, x))
    if type(x) is dict:
        return any(map(_unknown, x.values()))
    return False


def _digest(x):
    return sha256(dump(x).encode("utf-8")).hexdigest()


def observation(step, observed_input, state, rule, run, oracle):
    """Run approved local functions on separate input copies and freeze a handoff."""
    args = (observed_input, state)
    row = dict(step=step, input=deepcopy(observed_input), state=deepcopy(state), rule=rule,
               expected=deepcopy(oracle(*deepcopy(args))), actual=deepcopy(run(*deepcopy(args))))
    json_only(row)
    _check(row)
    return row


def _check(row, replay=False):
    valid_keys(row, ["step", "input", "state", "rule", "expected", "actual"] +
               (["attempt"] if replay else []))
    for key in ("step", "rule"):
        field(row, key)
    if replay:
        field(row, "attempt")
    require(isinstance(row["state"], dict), "State must be an object. Supply {} for no known extra state.")
    if _unknown(row):
        return "HOLD"
    return "PASS" if _same(row["expected"], row["actual"]) else "FAIL"


def _repeat(original, attempts):
    groups = {"exact_failure": [], "different_failure": [], "passed": [], "unknown": [],
              "changed_input_or_state": [], "changed_rule": []}
    for row in attempts:
        result = _check(row, replay=True)
        if result == "HOLD" or any(_unknown(original[k]) for k in ("input", "state", "expected")):
            group = "unknown"
        elif not all(_same(original[k], row[k]) for k in ("input", "state")):
            group = "changed_input_or_state"
        elif not all(_same(original[k], row[k]) for k in ("rule", "expected")):
            group = "changed_rule"
        elif result == "PASS":
            group = "passed"
        else:
            group = "exact_failure" if _same(row["actual"], original["actual"]) else "different_failure"
        groups[group].append(row["attempt"])
    count = len(groups["exact_failure"])
    n = count + len(groups["different_failure"]) + len(groups["passed"])
    if n == 0:
        status = "no_comparable_replays"
    elif count == 0:
        status = "not_reproduced_in_sample"
    elif count == n:
        status = "reproduced_on_each_comparable_replay"
    else:
        status = "reproduced_on_some_comparable_replays"
    return {"status": status, "exact": count, "comparable": n, "attempts_by_result": groups}


def diagnose(trace):
    """Inspect an ordered, linear trace. Replays are evidence, never extra initial observations."""
    json_only(trace)
    trace = deepcopy(trace)
    valid_keys(trace, ["case", "version", "order", "steps", "replays", "final"])
    case, version = field(trace, "case"), field(trace, "version")
    order, steps, replays = (trace[k] for k in ("order", "steps", "replays"))
    require(isinstance(order, list) and order and all(
        isinstance(s, str) and s.strip() == s and s for s in order)
        and len(order) == len(set(order)), "Declare a nonempty order of unique step names")
    require(isinstance(steps, list) and isinstance(replays, list), "Steps and replays must be lists")
    positions, grouped, seen = {}, {s: [] for s in order}, set()
    for row in steps:
        _check(row)
        name = row["step"]
        require(name in grouped and name not in positions, "Unexpected or duplicate original step " + name)
        positions[name] = row
    require(list(positions) == [s for s in order if s in positions], "Original steps are out of order")
    for item in replays:
        _check(item, replay=True)
        name, attempt = item["step"], item["attempt"]
        require(name in positions, "Replay without a matching original step")
        require((name, attempt) not in seen, "Duplicate replay identifier at " + name)
        seen.add((name, attempt))
        grouped[name].append(item)
    final = trace["final"]
    valid_keys(final, ["expected", "actual"])
    end = "HOLD" if _unknown(final) else "PASS" if _same(final["expected"], final["actual"]) else "FAIL"
    summary, issues, gaps, replay_issues = [], [], [], []
    unresolved_replays = False
    previous = None
    for name in order:
        row = positions.get(name)
        if row is None:
            gaps.append({"at": name, "reason": "missing_step"})
            summary.append({"step": name, "local": "HOLD", "earlier_failure": bool(issues)})
            previous = None
            continue
        if previous is not None and not _same(previous["actual"], row["input"]):
            gaps.append({"at": name, "reason": "unexplained_handoff"})
        local = _check(row)
        summary.append({"step": name, "local": local, "earlier_failure": bool(issues),
                        "snapshot_sha256": _digest(row), "replay_count": len(grouped[name])})
        trials = grouped[name]
        if local == "HOLD":
            gaps.append({"at": name, "reason": "unknown_evidence"})
        runs = _repeat(row, trials)
        observed = runs["attempts_by_result"]
        matched = set(observed["exact_failure"] + observed["different_failure"])
        comparable = runs["comparable"]
        unresolved_replays |= bool(observed["unknown"])
        detail = {"failures": len(matched), "comparable": comparable, "attempts_by_result": {
            "failed": [t["attempt"] for t in trials if t["attempt"] in matched],
            **{k: observed[k] for k in ("passed", "unknown", "changed_input_or_state", "changed_rule")}}}
        summary[-1]["replays"] = detail
        if local == "FAIL":
            anchor, rep, target = row, runs, issues
        elif matched:
            # The first failing replay is the observation to be replicated. Earlier attempts
            # describe frequency but cannot count as attempts to reproduce this new failure.
            i = next(i for i, r in enumerate(trials) if r["attempt"] in matched)
            anchor, target = trials[i], replay_issues
            rep = _repeat(anchor, trials[i+1:])
        else:
            previous = row
            continue
        target.append({"step": name, "snapshot": anchor, "issue_id": _digest([case, version, anchor])[:16],
                       "first_seen": anchor.get("attempt", "original"), "repeatability": rep,
                       "state": "known_issue" if rep["exact"] else "open_observation",
                       "root_cause": "unconfirmed", "repair": "unassessed",
                       "earlier_evidence_gap": bool(gaps)})
        previous = row
    if previous is not None and not _same(previous["actual"], final["actual"]):
        gaps.append({"at": "final", "reason": "unexplained_final_handoff"})
    if end == "HOLD":
        gaps.append({"at": "final", "reason": "unknown_final_reference_or_result"})
    if end == "FAIL" and not issues:
        gaps.append({"at": "final", "reason": "final_failure_not_localized"})
    process = "FAIL" if issues else "HOLD" if gaps else "PASS"
    counts = [r["replays"] for r in summary if "replays" in r]
    if any(r["failures"] for r in counts):
        replay_check = "FAIL"
    elif unresolved_replays:
        replay_check = "HOLD"
    elif any(r["comparable"] for r in counts):
        replay_check = "PASS"
    else:
        replay_check = "UNTESTED"
    statuses = (end, process, replay_check)
    verdict = "FAIL" if "FAIL" in statuses else "HOLD" if "HOLD" in statuses else "PASS"
    return {"case": case, "version": version, "verdict": verdict, "local_checks": process,
            "final_check": end, "first_observed_failure": issues[0]["step"] if issues else None,
            "replay_check": replay_check, "replay_only_issues": replay_issues,
            "steps": summary, "gaps": gaps, "issues": issues, "trace_sha256": _digest(trace),
            "scope": "Observed steps and exact replays within the declared version and recorded state"}
