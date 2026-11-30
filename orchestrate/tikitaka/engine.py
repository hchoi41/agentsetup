"""The tikitaka loop (charter §4, §6, §7). Engine code controls the loop, gates, access and records."""
from __future__ import annotations

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import access, follow_on as continuation, gates, preflight, profiles, prompts, schemas, selection
from .config import Job, Role, double_check_pair_present, extension_roles, no_reviewer_reason
from .role_names import PAIR, is_repeated_reviewer, primary_reviewers
from .runlog import (CONDUCTOR_DECISION, REASSIGNMENT, RunLog, append_records, decision_issue,
                     decision_line, read_list, record_decision)
from .seats import SeatResult, missing_effort, run_seat, tool_names

MAX_REINVOKE = 2
NO_QC_ROLE = "no QC role configured (qa_qc is optional): QA/QC stage not run"


class Escalation(Exception):
    def __init__(self, reason: str, decision_needed: str, *, entries=None, stop_calls=False):
        super().__init__(reason)
        self.reason, self.decision_needed = reason, decision_needed
        self.entries = entries
        self.stop_calls = stop_calls


def assignment_block(job: Job, *, has_carried_artifact=False) -> Escalation | None:
    """Check assignments before profile/login checks or any dispatch, including audit."""
    for name, role in job.roles.items():
        assignments = [(role.cli, role.model, role.effort, role.extra, name)]
        replacement = role.extra.get("replacement")
        if isinstance(replacement, dict):
            assignments.append((replacement.get("cli"), replacement.get("model"), replacement.get("effort"),
                                replacement, f"the replacement for {name}"))
        for cli, model, effort, options, assignment in assignments:
            if cli in ("claude", "codex") and (not isinstance(model, str) or not model.strip()):
                return Escalation(f"blocked: {name} has no model (the preset or job input must supply it)",
                                  f"supply a model for {assignment}", stop_calls=True)
            if missing_effort(cli, effort, options):
                return Escalation(f"blocked: {name} has no effort (the preset or job input must supply it)",
                                  f"supply an effort for {assignment}", stop_calls=True)
    if "judge" not in job.roles:
        return Escalation("blocked: judge not assigned", "assign judge in the preset")
    if "builder" not in job.roles and job.artifact is None and not has_carried_artifact:
        return Escalation("blocked: builder not assigned", "assign a builder or supply an artifact")
    if not primary_reviewers(job.roles):
        return Escalation(no_reviewer_reason(job.roles), "assign an accuracy or cold reviewer in the preset")
    return None


def _builder_decisions(tail, changes):
    if "<<<DECISIONS" not in tail and "DECISIONS>>>" not in tail:
        return []
    if changes is None:
        raise gates.DecisionError("DECISIONS must follow CHANGES")
    suffix = tail[changes.end():].strip()
    if not suffix and "<<<DECISIONS" in changes.group(1):
        return []
    m = re.fullmatch(r"<<<DECISIONS[ \t]*\r?\n(.*?)\r?\nDECISIONS>>>", suffix, re.S)
    if not m or "<<<DECISIONS" in tail[:changes.start()]:
        raise gates.DecisionError("expected one complete DECISIONS block after CHANGES")
    try:
        records = json.loads(m[1])
    except ValueError as e:
        raise gates.DecisionError(str(e)) from e
    return gates.validate_decisions(records)


def _json_reply(res: SeatResult) -> dict:
    if res.incomplete:
        raise gates.GateError(f"output incomplete (cut off): {res.cutoff_reason}")
    if res.returncode:
        raise gates.GateError(f"seat exited with code {res.returncode}")
    return gates.extract_json(res.text)


def _output_models(seat_log: Path) -> list[str]:
    try:
        record = json.loads(seat_log.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    return sorted(name for name, usage in record.get("modelUsage", {}).items()
                  if type(usage.get("outputTokens")) in (int, float) and usage["outputTokens"] > 0)


class Engine:
    def __init__(self, job: Job, run_dir: Path, *, hub: Path | None = None, session_id: str | None = None,
                 cli_overrides: list | None = None, dispatch=run_seat, check_tools: bool = True,
                 follow_on: Path | None = None, profile_check=None):
        self.job, self.hub, self.session_id = job, hub, session_id
        self.predecessor = Path(follow_on) if follow_on is not None else None
        if self.predecessor is not None:
            try:
                continuation.check_destination(run_dir, self.predecessor)
            except continuation.FollowOnError as e:
                raise Escalation(str(e), "select a fresh follow-on run directory", stop_calls=True) from e
        self.log = RunLog(run_dir)
        self.dispatch = dispatch
        self.check_tools = check_tools
        self.profile_check = profile_check
        self.cli_overrides = cli_overrides or []
        self.overrides = []
        self.spec = job.spec_path.read_text(encoding="utf-8")
        self.sources = "\n\n".join(f"--- {p.name} ---\n{p.read_text(encoding='utf-8')}" for p in job.source_paths)
        self.run_round = 0
        self.milestone = None
        self.round = 0
        self.v = 0
        self.supplied_text: str | None = None
        self.supplied_path = job.artifact
        self.follow_on: dict | None = None
        self.prior_decisions = []
        self.paused = set()
        self.decision_n = 0
        self.verdicts: list = []
        self.status = "running"
        self.preflight_error: str | None = None
        self.preflight_exit_code = 1
        self.stopped_by_cap = False
        self.replacements: list = []
        self.unfixable: list = []
        self.rejected_items: list = []
        self.qa_summary: dict = {}

    def _call(self, role_name: str, prompt: str, tag: str, milestone: str = "-", rnd="-", *,
              schema=None, assignment: Role | None = None) -> SeatResult:
        role = assignment if assignment is not None else self.job.roles[role_name]
        if role.seat in self.paused:
            raise Escalation(f"seat {role.seat} is paused", REASSIGNMENT, stop_calls=True)
        env = access.worker_env(role_name, self.overrides)
        options = {"schema": schema} if self.job.structured_output and schema is not None else {}
        res = self.dispatch(role, prompt, out_prefix=self.log.dir / "calls" / f"{tag}_{role.seat}", env=env, **options)
        self.log.add_tokens(role_name, role.seat, milestone, rnd, res.tokens, res.usage)
        self.log.event(f"{role_name} ({role.seat}, {role.cli}/{role.model}) -> {tag}: rc={res.returncode}, tokens={res.tokens}")
        if res.incomplete:
            self.log.add_cutoff(role_name, role.seat, res.cutoff_reason,
                                "user request" if "user-set" in res.cutoff_reason else "situation (runner)")
        return res

    def _cap_reached(self) -> bool:
        return self.job.token_cap is not None and self.log.total_tokens() >= self.job.token_cap

    def _run_cap(self, where: str) -> bool:
        if self.run_round < self.job.max_run_rounds:
            return False
        self.stopped_by_cap = True
        self.log.event(f"stopped by cap: max_run_rounds={self.job.max_run_rounds} reached {where}")
        return True

    def _artifact_path(self, v: int) -> Path:
        return self.log.dir / "artifacts" / f"v{v}_{self.job.artifact_name}"

    def _agree(self, decision_type: str, key: str, action: str, reasons: str, evidence: str) -> dict:
        judge = self.job.roles["judge"]
        model = f"{judge.model}/{judge.effort}"
        prompt = prompts.agreement(decision_type, action, reasons, evidence, model)
        schema = schemas.agreement(decision_type)
        for attempt in range(MAX_REINVOKE + 1):
            self.log.event(f"agreement proposal {key}: action={action!r}, reasons={reasons!r}")
            res = self._call("judge", prompt, f"agree_{key}_{attempt}", schema=schema)
            try:
                d = gates.validate_agreement(_json_reply(res), decision_type=decision_type)
                returned_action = d["proposal"]["action"]
                if returned_action != action:
                    raise gates.GateError(f"proposal action differs: sent {action!r}, returned {returned_action!r}")
                rec = self.log.add_agreement(d, key)
                self.log.event(f"agreement {key}: agree={d['agree']} (seq {rec['seq']})")
                return rec
            except gates.GateError as e:
                self.log.event(f"agreement {key} invalid (attempt {attempt + 1}): {e}")
        raise Escalation(f"judge returned no valid agreement for {key}", f"decide {decision_type} yourself")

    def require_gate(self, key: str):
        if not self.log.gate_passed(key):
            raise Escalation(f"gate {key} has no valid judge agreement", f"approve or revise {key}")

    def consult(self, step: str, question: str) -> str:
        res = self._call("judge", f"You are the JUDGE, consulted by the orchestrator on step '{step}'. Answer briefly.\n\n{question}",
                         f"consult_{len(list((self.log.dir / 'consultations').glob('*.json'))) + 1}")
        self.log.add_consultation(step, question, res.text, self.job.roles["judge"].model)
        return res.text

    def _extensions(self, stage: str, inputs: str) -> str:
        outs = []
        for role in extension_roles(self.job, stage):
            res = self._call(role.name, prompts.extension(role, inputs), f"ext_{stage}_{role.name}")
            self.log.write_json(f"extensions/{stage}_{role.name}.json", {"output": res.text, "hands_off_to": role.hands_off_to})
            outs.append(f"[{role.name} -> {role.hands_off_to}]\n{res.text}")
        return "\n\n".join(outs)

    def _plan(self, research: str) -> str:
        j = self.job
        roles = "\n".join(f"- {n}: seat {r.seat} ({r.cli} {r.model} {r.effort})".rstrip() for n, r in j.roles.items())
        functions_heading = "## Planned functions"
        if "qa_qc" in j.roles:
            functions_heading += " (QA/QC checks these)"
        plan = (f"# Plan — {j.name}\n\n## Brief\n{j.brief}\n\n{functions_heading}\n"
                + "\n".join(f"{i + 1}. {f}" for i, f in enumerate(j.planned_functions))
                + "\n\n## Milestones\n" + ("\n".join(f"- {m}" for m in j.milestones) or "- none (one loop, m1)")
                + f"\n\n## Roles\n{roles}\n\n## Loop\nmax_iterations={j.max_iterations} per milestone loop; "
                  f"max_run_rounds={j.max_run_rounds} across the run; token_cap={j.token_cap}\n"
                + (f"\n## Research\n{research}\n" if research else ""))
        if self.follow_on:
            plan += "\n## Follow-on\n" + json.dumps(self.follow_on, ensure_ascii=False, indent=1) + "\n"
            if self.prior_decisions:
                plan += "\nPredecessor decisions:\n" + json.dumps(self.prior_decisions, ensure_ascii=False, indent=1) + "\n"
        (self.log.dir / "plan.md").write_text(plan, encoding="utf-8")
        return plan

    def _source_check(self, record):
        role = self.job.roles["source_checker"]
        prompt = prompts.source_check(role, record, self.spec, self.sources)
        schema = schemas.source_check(record["id"])
        error = ""
        for attempt in range(MAX_REINVOKE + 1):
            tag = f"{self.milestone}_r{self.round}_source_check_{self.decision_n}_{attempt}"
            try:
                res = self._call(role.name, prompt, tag, self.milestone, self.round, schema=schema)
                reply = gates.validate_source_check(_json_reply(res), record)
            except (gates.GateError, preflight.PreflightError, OSError, ValueError) as e:
                error = str(e)
                self.log.event(f"gate REJECT source check {record['id']} attempt {attempt + 1}: {error}")
                continue
            self.log.event(f"gate PASS source check {record['id']} by {role.seat}: confirmed={reply['confirmed']}")
            return reply, reply["reason"]
        return None, f"no valid source check after {MAX_REINVOKE + 1} attempts: {error}"

    def _decisions(self, records):
        for record in records:
            self.decision_n += 1
            routing = gates.route_decision(record, can_check=self.job.can_check_sources)
            if routing["code_route"] == "source_check":
                reply, reason = self._source_check(record)
                confirmed = reply is not None and reply["confirmed"]
                routing.update(initial_code_route="source_check", code_route="proceed" if confirmed else "issue_up",
                               why=reason)
                if reply is not None:
                    routing["source_check"] = reply
                if confirmed:
                    record = {**record, "checks": [*record["checks"], *reply["checks"]]}
                    routing["source_checked_by"] = self.job.roles["source_checker"].seat
            entry = record_decision(self.log.dir, record, routing, milestone=self.milestone, rnd=self.round)
            if entry["code_route"] == "issue_up":
                issue = decision_issue(entry)
                raise Escalation(issue["reason"], CONDUCTOR_DECISION, entries=[issue], stop_calls=True)

    def _build(self, plan: str, prev: str | None, improvements: list | None, milestone: str, rnd: int, extra: str,
               *, candidate=False):
        if "builder" not in self.job.roles:
            raise Escalation("blocked: builder not assigned", "assign a builder for the required revision")
        res = self._call("builder", prompts.builder(self.job, plan, self.spec, self.sources, prev, improvements, extra),
                         f"{milestone}_r{rnd}_build", milestone, rnd)
        art = re.search(r"^<<<ARTIFACT[ \t]*\r?\n(.*)\nARTIFACT>>>[ \t]*\r?$", res.text, re.S | re.M)
        if not art or res.incomplete:
            raise Escalation("builder returned no complete artifact block", "inspect calls/*build* and decide")
        if candidate and res.returncode:
            raise Escalation(f"fix builder exited with code {res.returncode}", "inspect the fix attempt")
        tail = res.text[art.end():]
        chg = re.search(r"^<<<CHANGES[ \t]*\r?\n(.*?)\nCHANGES>>>[ \t]*\r?$", tail, re.S | re.M)
        version = self.v + 1
        folder = self.log.dir / ("qafix" if candidate else "artifacts")
        folder.mkdir(exist_ok=True)
        path = folder / self._artifact_path(version).name
        path.write_text(art.group(1), encoding="utf-8")
        note = folder / f"v{version}.changes.md"
        note.write_text(chg.group(1) if chg else "(no change note)", encoding="utf-8")
        if not candidate:
            self.v = version
        self.log.event(f"builder wrote {path.relative_to(self.log.dir).as_posix()} "
                       f"(change note {note.relative_to(self.log.dir).as_posix()})")
        self._decisions(_builder_decisions(tail, chg))
        return art.group(1)

    def _round_artifact(self, plan, artifact, improvements, mk, rnd) -> str:
        if "builder" in self.job.roles:
            extra = self._extensions("build", plan)
            return self._build(plan, artifact, improvements, mk, rnd, extra)
        if self.v or self.supplied_text is None:
            raise Escalation("blocked: builder not assigned", "assign a builder for the required revision")
        self._extensions("build", plan)
        self.v = 1
        path = self._artifact_path(1)
        path.write_bytes(self.supplied_text.encode("utf-8"))
        note = f"supplied artifact {self.supplied_path}"
        (self.log.dir / "artifacts/v1.changes.md").write_text(note, encoding="utf-8")
        self.log.event(f"v1: {note}")
        return path.read_text(encoding="utf-8")

    def _review_one(self, role_name: str, artifact: str, milestone: str, rnd: int, *,
                    version=None, extra="") -> dict | None:
        role = self.job.roles[role_name]
        version = version or f"v{self.v}"
        replacement = role.extra.get("replacement")
        seats = [role]
        if replacement:
            seats.append(_replacement_role(role, replacement))
        for idx, r in enumerate(seats):
            if idx:
                if r.seat in self.paused:
                    raise Escalation(f"seat {r.seat} is paused", REASSIGNMENT, stop_calls=True)
                self.replacements.append({"role": role_name, "from": role.seat, "to": r.seat})
                self.log.event(f"seat replacement for {role_name}: {role.seat} -> {r.seat}")
            p = (prompts.accuracy(r, version, artifact, self.spec, self.sources) if gates.review_letter(role_name) == "A"
                 else prompts.cold(r, version, artifact, self.spec))
            schema = schemas.review(role_name, r.seat)
            check_models = r.cli == "claude" and not {"Agent", "Workflow"}.isdisjoint(tool_names(r))
            for attempt in range(MAX_REINVOKE + 1):
                suffix = f"repl{attempt}" if idx else str(attempt)
                tag = f"{milestone}_r{rnd}_{role_name}_{suffix}"
                res = self._call(role_name, p + extra, tag, milestone, rnd, assignment=r, schema=schema)
                try:
                    if check_models:
                        models = _output_models(self.log.dir / "calls" / f"{tag}_{r.seat}.seatlog.json")
                        if len(models) > 1:
                            raise gates.GateError(f"output from models {models}; one assigned model expected")
                        if models and models[0] != r.model:
                            raise gates.GateError(f"output from model {models[0]!r}; assigned model is {r.model!r}")
                        if not models:
                            self.log.event(f"review {role_name}/{r.seat} attempt {attempt + 1}: models not reported")
                    d = gates.validate_review(_json_reply(res), role=role_name, seat=r.seat)
                    if d["artifact_version"] != version:
                        raise gates.GateError(f"review artifact_version {d['artifact_version']!r} != dispatched version {version!r}")
                    self.log.write_json(f"reviews/{milestone}_r{rnd}_{role_name}_{r.seat}.json", d)
                    self.log.event(f"gate PASS review {role_name}/{r.seat}: verdict={d['verdict']}, issues={len(d['issues'])}")
                    return d
                except gates.GateError as e:
                    self.log.event(f"gate REJECT review {role_name}/{r.seat} attempt {attempt + 1}: {e}")
        return None

    def _review_set(self, milestone: str, rnd: int, *, run_round=None) -> list:
        dc = access.double_check_state(self.job, session_id=self.session_id,
                                       run_round=self.run_round if run_round is None else run_round)
        self.log.write_json("double_check.json", {**dc, "milestone": milestone, "round": rnd})
        names = primary_reviewers(self.job.roles)
        if dc["active"]:
            if not double_check_pair_present(self.job):
                raise Escalation("double-check is active but the job config has no accuracy_reviewer_2/cold_reviewer_2",
                                 "add the second reviewer pair or turn double-check off")
            names.extend(PAIR)
        return names

    def run(self, *, preflight_only: bool = False) -> str:
        j = self.job
        use_auditor = True
        try:
            self._preflight()
            if preflight_only:
                self.status = "preflight_ok"
                return self.status
            self.milestone = "plan"
            research = ""
            if "researcher" in j.roles:
                research = self._call("researcher", f"You are the RESEARCHER. Research best practices and technical details for this brief; "
                                                    f"cite a source for every claim.\n\n{j.brief}", "research").text
            research += self._extensions("before_plan", j.brief)
            plan = self._plan(research)
            self._agree("plan_approval", "plan_approval", "approve plan.md", "plan written from the job brief",
                        f"PLAN:\n{plan}\n\nSPEC:\n{self.spec}")
            self.require_gate("plan_approval")
            artifact = self.supplied_text if self.follow_on else None
            for k, milestone in enumerate(j.milestones or ["m1"], start=1):
                mk = f"m{k}"
                artifact, cap_reason = self._milestone_loop(plan, mk, artifact)
                artifact_state = f"final version v{self.v}" if self.v else "no artifact was built"
                reasons = f"loop ended; {artifact_state}; stopped_by_cap={self.stopped_by_cap}"
                if cap_reason:
                    reasons += f". {cap_reason}"
                self._agree("milestone", f"milestone_{mk}", f"declare milestone {mk} ({milestone}) reached",
                            reasons,
                            f"ARTIFACT v{self.v}:\n{artifact or ''}\n\nLAST VERDICT:\n{json.dumps(self.verdicts[-1] if self.verdicts else {}, ensure_ascii=False)}")
                self.require_gate(f"milestone_{mk}")
            if "qa_qc" in j.roles:
                self.milestone, self.round = "qa", 0
                artifact = self._qa_phase(artifact)
                qa_evidence = json.dumps(self.qa_summary, ensure_ascii=False, indent=1)
                if self.qa_summary["qa"] == "unavailable":
                    finish_reason = "final milestone agreed; QC report unavailable"
                    qa_evidence = f"QC report unavailable: {self.qa_summary['qa_error']}\n\n{qa_evidence}"
                else:
                    finish_reason = "final milestone agreed; advisory QC findings and fix disposition recorded"
                    qa_evidence = (self.log.dir / "qa.json").read_text(encoding="utf-8") + "\n\n" + qa_evidence
            else:
                self.log.event(NO_QC_ROLE)
                finish_reason = "judge agreed to the final milestone"
                qa_evidence = NO_QC_ROLE
            self.milestone, self.round = "finish", 0
            self._agree("finish", "finish", f"finish: adopt v{self.v}", finish_reason,
                        f"ARTIFACT v{self.v}:\n{artifact}\n\nQA:\n{qa_evidence}")
            self.require_gate("finish")
            self.status = "finished"
        except gates.DecisionError as e:
            self.status, use_auditor = "escalated", False
            self.log.issue_up(f"invalid decision record: {e}", CONDUCTOR_DECISION, self.milestone, self.round)
        except Escalation as e:
            self.status = "escalated"
            self.log.issue_up(e.reason, e.decision_needed, self.milestone, self.round, entries=e.entries)
            use_auditor = j.preset_report is None and not e.stop_calls
        except preflight.PreflightError as e:
            self.status = "preflight_failed"
            self.preflight_error = str(e)
            if isinstance(e, selection.SelectionError):
                use_auditor = False
                self.preflight_exit_code = e.returncode
            self.log.event("PREFLIGHT FAILED: " + " ".join(self.preflight_error.splitlines()))
        finally:
            self._audit(use_seat=use_auditor and not preflight_only)
        return self.status

    def _record_roles(self):
        j = self.job
        rows = (j.preset_report or {}).get("roles", {})
        records = {}
        for name, role in j.roles.items():
            record = _assignment_record(role)
            rep = role.extra.get("replacement")
            if isinstance(rep, dict) and rep.get("cli") and rep.get("seat"):
                record["replacement"] = _assignment_record(_replacement_role(role, rep))
            record["source"] = rows.get(name, {}).get("source", "job config")
            if j.preset_report and name in j.preset_report["empty"]:
                record["fallback"] = True
            records[name] = record
        self.log.write_json("roles_resolved.json", {"roles": records, "preset_report": j.preset_report})
        return records

    def _preflight(self):
        self.log.event(selection.check(self.job, self.hub))
        records = self._record_roles()
        old_roles = {}
        if self.predecessor is not None:
            try:
                self.follow_on, self.supplied_text, self.prior_decisions, old_roles = continuation.read(
                    self.predecessor, preserve_artifact_newlines="builder" not in self.job.roles)
            except (ValueError, OSError, KeyError, TypeError, IndexError) as e:
                raise Escalation(f"follow-on refused: {e}", "inspect the predecessor and start a follow-on run",
                                 stop_calls=True) from e
            self.log.write_json("follow_on.json", self.follow_on)
            if self.supplied_text is not None:
                self.supplied_path = Path(self.follow_on["carried"]["artifact"])
        block = assignment_block(self.job, has_carried_artifact=self.supplied_text is not None)
        if block:
            raise block
        if "builder" not in self.job.roles and self.supplied_text is None:
            try:
                self.supplied_text = self.supplied_path.read_bytes().decode("utf-8")
            except (OSError, UnicodeError) as e:
                raise Escalation("blocked: builder not assigned",
                                 f"supply a readable UTF-8 artifact or assign a builder; {self.supplied_path}: {e}") from e
        self.overrides = access.active_overrides(project=self.job.project, session_id=self.session_id, hub=self.hub,
                                                 cli_overrides=self.cli_overrides)
        rejected = access.reject_agent_overrides(self.job.raw, self.log.dir)
        self.log.write_json("overrides.json", {"accepted": self.overrides, "rejected": rejected})
        for r in rejected:
            self.log.event(f"override from {r['source']} REJECTED (agent-writable source)")
        if self.job.double_check_source.startswith("ignored"):
            self.log.event("job-config double_check ignored: not from a user-owned source")
        if self.follow_on:
            self._check_reassignment(old_roles, records)
        for role in self.job.roles.values():
            tool_names(role)
            rep = role.extra.get("replacement")
            if isinstance(rep, dict) and rep.get("seat") and rep.get("cli"):
                tool_names(_replacement_role(role, rep))
        if self.check_tools:
            if self.profile_check and self.profile_check(self.job) is not None:
                raise Escalation("profile check requires a user decision", "resolve the assigned profiles", stop_calls=True)
            for cli in sorted({r.cli for r in self.job.roles.values() if r.cli in ("codex", "claude")}):
                preflight.resolve_application(cli)
            used = profiles.resolve_job_profiles(self.job)
            self.log.event("profiles: " + ", ".join(f"{r}={p.name}" for r, p in sorted(used.items())))
            if used:
                records = self._record_roles()
                if self.follow_on:
                    self._check_reassignment(old_roles, records)
            preflight.run_logins(self.job.raw.get("require_logins", []), self.job.raw.get("login_commands"))
        self.log.event("preflight ok")

    def _check_reassignment(self, old_roles, records):
        try:
            continuation.check_reassignment(self.follow_on["carried"]["seat_rulings"], old_roles, records)
        except (continuation.FollowOnError, KeyError, TypeError) as e:
            raise Escalation(f"follow-on refused: {e}", REASSIGNMENT, stop_calls=True) from e

    def _milestone_loop(self, plan: str, mk: str, artifact: str | None) -> tuple[str | None, str]:
        j = self.job
        self.milestone, self.round = mk, 0
        if self._run_cap(f"before {mk}"):
            return artifact, f"max_run_rounds={j.max_run_rounds} withheld all rounds for {mk}; artifact v{self.v} unchanged"
        improvements = None
        if self.follow_on and mk == "m1":
            improvements = self.follow_on["carried"]["improvements"]
            if not improvements and artifact is not None:
                improvements = [f"Revise only what the follow-on reason requires. {self.follow_on['reason']}"]
        for rnd in range(1, j.max_iterations + 1):
            self.milestone, self.round = mk, rnd
            if self._cap_reached():
                self.stopped_by_cap = True
                self.log.event(f"stopped by cap: token_cap {j.token_cap} reached before round {rnd}")
                if not self.v and (j.preset_report is not None or self.follow_on):
                    raise Escalation("token cap reached before the first artifact review", "decide the token cap for a follow-on run")
                break
            self.run_round += 1
            artifact = self._round_artifact(plan, artifact, improvements, mk, rnd)
            names = self._review_set(mk, rnd)
            empty = primary_reviewers((j.preset_report or {}).get("empty", []))
            for name in empty:
                self.log.event(f"{name} not run (empty in preset)")
            with ThreadPoolExecutor(max_workers=len(names)) as ex:
                reviews = list(ex.map(lambda n: self._review_one(n, artifact, mk, rnd), names))
            if j.preset_report is not None or any(is_repeated_reviewer(n) for n in names):
                self.log.write_json(f"reviews/{mk}_r{rnd}_review_set.json", {"ran": names, "not_run": empty})
            missing = [n for n, r in zip(names, reviews) if r is None]
            if missing:
                raise Escalation(f"incomplete review set in {mk} r{rnd}: no valid review from {missing}",
                                 "re-run, replace the seat, or stop the run as 'stopped: incomplete reviews'")
            try:
                gates.check_unique_ids(reviews)
            except gates.GateError as e:
                raise Escalation(str(e), "resolve the duplicate review issue IDs") from e
            self._extensions("review", artifact)
            verdict = self._verdict(plan, artifact, reviews, mk, rnd)
            self.rejected_items += [i for i in verdict["items"] if i["decision"] == "reject"]
            self.unfixable += [i for r in reviews for i in r["issues"] if not i["fixable_in_loop"]]
            if verdict["improvement_necessary"] == "no":
                self.log.event(f"judge: improvement_necessary=no -> exit loop at {mk} r{rnd}")
                return artifact, ""
            if self._run_cap(f"at {mk} r{rnd}"):
                return artifact, (f"max_run_rounds={j.max_run_rounds} stopped the requested revision at {mk} r{rnd}; "
                                  f"artifact v{self.v} unchanged")
            if rnd == j.max_iterations:
                self.stopped_by_cap = True
                self.log.event(f"stopped by cap: max_iterations={j.max_iterations} reached at {mk}")
                return artifact, ""
            improvements = verdict["improvements"]
        return artifact, ""

    def _seat_rulings(self, rulings):
        entries, issues = [], []
        for ruling in rulings:
            seat, role, reason = ruling["seat"], ruling["role"], ruling["reason"]
            self.paused.add(seat)
            entry = {**ruling, "run_round": self.run_round, "milestone": self.milestone, "t": self.log.now()}
            entries.append(entry)
            failure = f"issue up: judge ruled seat {seat} ({role}) unsuitable at round {self.run_round}: {reason}"
            self.log.event(f"{failure}; seat paused")
            issues.append({**entry, "kind": "seat_ruling", "round": self.round, "ruling_reason": reason,
                           "reason": failure, "decision_needed": REASSIGNMENT})
        append_records(self.log.dir / "seat_rulings.json", entries)
        raise Escalation(issues[0]["reason"], REASSIGNMENT, entries=issues, stop_calls=True)

    def _verdict(self, plan, artifact, reviews, mk, rnd) -> dict:
        process = (self.log.dir / "process.md").read_text(encoding="utf-8")
        seats = {r.seat: n for n, r in self.job.roles.items()}
        for r in self.job.roles.values():
            rep = r.extra.get("replacement")
            if isinstance(rep, dict) and rep.get("seat") and rep.get("cli"):
                seats.setdefault(rep["seat"], r.name)
        p = prompts.judge(f"v{self.v}", rnd, self.job.max_iterations, plan, process, artifact, self.spec, self.sources, reviews,
                          self.verdicts, run_round=self.run_round, seats=seats, intent=self.job.intent,
                          can_check=self.job.can_check_sources)
        schema = schemas.verdict()
        for attempt in range(MAX_REINVOKE + 1):
            res = self._call("judge", p, f"{mk}_r{rnd}_judge_{attempt}", mk, rnd, schema=schema)
            try:
                d = gates.validate_verdict(_json_reply(res), reviews, run_round=self.run_round, seats=seats)
            except gates.DecisionError:
                raise
            except gates.GateError as e:
                self.log.event(f"gate REJECT verdict {mk} r{rnd} attempt {attempt + 1}: {e}")
                continue
            self.verdicts.append(d)
            self.log.write_json(f"verdicts/{mk}_r{rnd}_judge.json", d)
            self.log.event(f"gate PASS verdict {mk} r{rnd}: improvement_necessary={d['improvement_necessary']}, driving={len(d['_driving'])}")
            if d.get("seat_rulings"):
                self._seat_rulings(d["seat_rulings"])
            self._decisions(d.get("decisions", []))
            return d
        raise Escalation(f"no valid judge verdict in {mk} r{rnd}", "inspect the judge outputs and decide")

    def _qa(self, artifact: str, tag: str) -> dict:
        role = self.job.roles["qa_qc"]
        functions = self.job.planned_functions
        prompt = prompts.qa(functions, f"v{self.v}", artifact, role.seat)
        schema = schemas.qa(len(functions))
        last_error = ""
        for attempt in range(MAX_REINVOKE + 1):
            res = self._call("qa_qc", prompt, f"{tag}_{attempt}", schema=schema)
            try:
                d = gates.validate_qa(_json_reply(res), functions=functions, artifact_text=artifact)
                self.log.write_json(f"{tag}.json", d)
                return d
            except (gates.GateError, TypeError) as e:
                last_error = str(e)
                self.log.event(f"gate REJECT {tag} attempt {attempt + 1}: {e}")
        raise gates.GateError(last_error)

    def _qa_phase(self, artifact: str) -> str:
        try:
            q = self._qa(artifact, "qa")
        except gates.GateError as e:
            reason = "no valid QC report" if self.v else "no artifact built"
            self.qa_summary = {"qa": "unavailable", "qa_version": f"v{self.v}", "qa_error": str(e),
                               "qa_fix": {"status": "skipped", "reason": reason}}
            self.log.event(f"QC report unavailable for v{self.v}: {e}")
            return artifact
        findings = [
            {"id": row["id"], "function": function, "kind": row["kind"], "note": row["note"]}
            for function, row in zip(self.job.planned_functions, q["results"]) if row["result"] == "fail"
        ]
        real = [f for f in findings if f["kind"] == "real"]
        counts = {"pass": len(q["results"]) - len(findings), "fail": len(findings),
                  "real": len(real), "cosmetic": len(findings) - len(real)}
        self.qa_summary = {"qa": "advisory", "qa_version": f"v{self.v}", "qa_findings": findings,
                           "qa_counts": counts, "qa_fix": {"status": "not requested"}}
        self.log.write_json("qa_findings.json", findings)
        self.log.event(f"QC findings (advisory) for v{self.v}: {counts['real']} real, "
                       f"{counts['cosmetic']} cosmetic (qa_findings.json)")
        if not self.v:
            outcome = {"status": "skipped", "reason": "no artifact built"}
        elif not self.job.qa_fix:
            return artifact
        elif not real:
            outcome = {"status": "skipped", "reason": "no real findings"}
        elif self._run_cap("before the QC fix"):
            outcome = {"status": "skipped", "reason": "max_run_rounds reached"}
        elif "builder" not in self.job.roles:
            outcome = {"status": "skipped", "reason": "no builder assigned"}
        else:
            try:
                artifact, outcome = self._bounded_fix(q, real, artifact)
            except gates.DecisionError as e:
                self.qa_summary["qa_fix"] = {"status": "interrupted", "reason": str(e)}
                self.log.event(f"QC fix interrupted: {e} (final v{self.v})")
                raise
            except Escalation as e:
                if e.stop_calls:
                    self.qa_summary["qa_fix"] = {"status": "interrupted", "reason": e.reason}
                    self.log.event(f"QC fix interrupted: {e.reason} (final v{self.v})")
                    raise
                outcome = {"status": "not accepted", "reason": e.reason}
        self.qa_summary["qa_fix"] = outcome
        self.log.event(f"QC fix {outcome['status']}: {outcome['reason']} (final v{self.v})")
        return artifact

    def _bounded_fix(self, q, real, original):
        self.milestone, self.round = "qafix", 1
        names = [n for n in self._review_set("qafix", 1, run_round=self.run_round + 1)
                 if gates.review_letter(n) == "A"]
        if not names:
            return original, {"status": "skipped", "reason": "no accuracy reviewer assigned"}
        self.run_round += 1
        self.qa_summary["qa_fix"] = {
            "status": "interrupted", "reason": f"fix started at run-wide round {self.run_round} and did not complete",
        }
        self.log.event(f"QC fix starts at run-wide round {self.run_round}")
        work = [f"[QA-{f['id']}] {f['function']}: {f['note']}" for f in real]
        scope = "Change only the functions listed below to address their real QC findings."
        plan = (self.log.dir / "plan.md").read_text(encoding="utf-8")
        fixed = self._build(plan, original, [scope, *work], "qafix", 1, "", candidate=True)
        version = self.v + 1
        comparison = (f"\n===== FIX SCOPE =====\n{scope}\n" + "\n".join(work)
                      + f"\n===== PRE-FIX ARTIFACT v{self.v} =====\n{original}\n")
        fix_reviews = [self._review_one(n, fixed, "qafix", 1, version=f"v{version}", extra=comparison) for n in names]
        for review, name in zip(fix_reviews, names):
            if review is not None:
                self.log.write_json(f"reviews/qafix_{name}_{review['seat']}.json", review)
        if any(r is None for r in fix_reviews):
            return original, {"status": "not accepted", "reason": "incomplete accuracy review set"}
        try:
            gates.check_unique_ids(fix_reviews)
        except gates.GateError as e:
            return original, {"status": "not accepted", "reason": str(e)}
        prompt = prompts.qa_fix_acceptance(q, fix_reviews, fixed, self.job.roles["judge"].model) + comparison
        schema = schemas.qa_fix_acceptance()
        for attempt in range(MAX_REINVOKE + 1):
            tag = "qafix_acceptance" if attempt == 0 else f"qafix_acceptance_retry{attempt}"
            res = self._call("judge", prompt, tag, "qafix", 1, schema=schema)
            try:
                acc = gates.validate_qa_fix_acceptance(_json_reply(res), fix_reviews)
                break
            except gates.GateError as e:
                self.log.event(f"gate REJECT qa_fix_acceptance attempt {attempt + 1}: {e}")
        else:
            return original, {"status": "not accepted", "reason": "no valid fix acceptance"}
        self.log.write_json("verdicts/qafix_judge.json", acc)
        if not acc["accept"]:
            return original, {"status": "not accepted", "reason": acc["reasons"]}
        # Follow-on readers select the highest version in artifacts/. Publish the artifact last.
        path = self._artifact_path(version)
        stage = self.log.dir / "qafix"
        note = f"v{version}.changes.md"
        (stage / note).replace(path.parent / note)
        (stage / path.name).replace(path)
        self.v = version
        return fixed, {"status": "accepted", "reason": acc["reasons"]}

    def _digest(self) -> str:
        files = sorted(str(p.relative_to(self.log.dir)).replace("\\", "/") for p in self.log.dir.rglob("*")
                       if p.is_file() and "calls" not in p.parts)
        decisions = read_list(self.log.dir / "decisions.json")
        issues = read_list(self.log.dir / "issue_ups.json")
        digest = {
            "job": self.job.name, "status": self.status, "final_version": f"v{self.v}", "stopped_by_cap": self.stopped_by_cap,
            "run_rounds": self.run_round, "max_run_rounds": self.job.max_run_rounds,
            "verdicts": [{k: v for k, v in d.items() if k != "_driving"} for d in self.verdicts],
            "rejected_items": self.rejected_items, "unfixable_issues": self.unfixable, "replacements": self.replacements,
            "cutoffs": self.log.cutoffs, "tokens_total": self.log.total_tokens(), "tokens": self.log.tokens,
            "decisions": decisions, "issue_ups": issues, "seat_rulings": read_list(self.log.dir / "seat_rulings.json"),
            "counts": {"decide_and_go": sum(d["code_route"] == "proceed" for d in decisions), "issue_ups": len(issues),
                       "defects": sum(d["defect"] is not None for d in decisions)},
            "process": (self.log.dir / "process.md").read_text(encoding="utf-8"), "files": files,
            **self.qa_summary,
        }
        if "qa_qc" not in self.job.roles:
            digest["qa"] = "not configured"
        return json.dumps(digest, ensure_ascii=False, indent=1)

    def _audit(self, *, use_seat=True):
        digest = self._digest()
        (self.log.dir / "audit_digest.json").write_text(digest, encoding="utf-8")
        text = ""
        if use_seat and "auditor" in self.job.roles and self.job.roles["auditor"].cli != "internal":
            try:
                text = self._call("auditor", prompts.auditor(digest), "audit").text.strip()
            except Exception as e:
                self.log.event(f"auditor seat failed: {e}")
        data = json.loads(digest)
        if not text:
            text = _fallback_audit(data)
        elif data.get("qa") in ("advisory", "unavailable"):
            text += "\n\n" + _qc_audit(data)
        (self.log.dir / "AUDIT.md").write_text(text + "\n", encoding="utf-8")


def _replacement_role(role, rep: dict):
    return Role(role.name, rep["seat"], rep["cli"], rep.get("model", ""), rep.get("effort", ""), role.stage,
                extra={k: v for k, v in rep.items() if k not in ("seat", "cli", "model", "effort")})


def _assignment_record(role):
    profile = role.extra.get("profile")
    result = {"seat": role.seat, "cli": role.cli, "model": role.model, "effort": role.effort, "profile": profile}
    for key in ("tools", "read_dirs", "ultracode"):
        if key in role.extra:
            result[key] = role.extra[key]
    if role.cli in ("internal", "fake"):
        result["profile"] = role.cli
    if role.cli == "fake" and role.extra.get("script"):
        result["script"] = os.path.normcase(str(Path(role.extra["script"]).resolve()))
    if role.cli in profiles.CLIS and profile:
        path = role.extra.get("_profile_path")
        if not path:
            path = Path(profile).expanduser() if any(c in profile for c in "/\\~") else profiles.home() / f".{profile}"
        path = Path(path).resolve()
        result.update(profile=path.name.lstrip("."), profile_path=os.path.normcase(str(path)))
    return result


def _qc_audit(d: dict) -> str:
    if d["qa"] == "unavailable":
        lines = ["## QC report unavailable", "", f"Version submitted: {d['qa_version']}.",
                 f"Last gate error: {d['qa_error']}"]
    else:
        lines = ["## QC findings (advisory)", "",
                 f"QC read {d['qa_version']}. Evidence: qa.json and qa_findings.json.", ""]
        lines += [f"- {f['id']} ({f['kind']}) {f['function']} — {f['note']}" for f in d["qa_findings"]] or ["- none"]
    fix = d["qa_fix"]
    lines += ["", f"QC fix: {fix['status']}" + (f" — {fix['reason']}" if "reason" in fix else "")]
    return "\n".join(lines)


def _fallback_audit(d: dict) -> str:
    lines = [f"# Audit — {d['job']}", "", f"**Outcome:** {d['status']}; final version {d['final_version']}; "
             f"stopped by cap: {d['stopped_by_cap']}; tokens: {d['tokens_total']}."]
    if d.get("qa") == "not configured":
        lines += ["", NO_QC_ROLE]
    elif d.get("qa") in ("advisory", "unavailable"):
        lines += ["", _qc_audit(d)]
    lines += ["", "## Judge verdicts"]
    for v in d["verdicts"]:
        lines.append(f"- {v.get('artifact_version')}: improvement necessary = {v['improvement_necessary']} "
                     f"({len(v['items'])} items) — evidence: verdicts/")
    rej = [f"- {i['id']}: {i['reason']}" for i in d["rejected_items"]] or ["- none"]
    cut = [f"- {c}" for c in d["cutoffs"]] or ["- none"]
    decisions = [f"- {r['matter']} — {decision_line(r)}. {r['why']}" for r in d["decisions"]] or ["- none"]
    issues = [f"- {i['reason']} — {i['decision_needed']}" for i in d["issue_ups"]] or ["- none"]
    counts = d["counts"]
    lines += ["", "## Rejected items", *rej, "", "## Cut-offs", *cut, "", "## Decide-and-go's and issue-ups",
              f"Decide-and-go's: {counts['decide_and_go']}. Issue-ups: {counts['issue_ups']}. Defects: {counts['defects']}.",
              "", *decisions, "", "## Issue-ups", *issues, "", "## Evidence files", *[f"- {f}" for f in d["files"]]]
    return "\n".join(lines)
