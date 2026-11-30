"""Preset selection, assignment, launch records and review routing."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import FAKE, role

from tikitaka import gates, preflight, presets, profiles, seats
from tikitaka.__main__ import main
from tikitaka.config import ConfigError, Role, extension_roles, load_job, validate_job
from tikitaka.engine import Engine


PAIR_ONLY_REASON = (
    "blocked: no reviewer assigned (no accuracy_reviewer or cold_reviewer line; "
    "accuracy_reviewer_2 and cold_reviewer_2 are the double-check pair and run only alongside them)"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def put(text, stem="preset-1"):
    return write(presets.presets_dir() / f"{stem}.txt", text)


def profile(name, marker):
    write(profiles.home() / f".{name}" / marker, "{}")


def snapshot(root):
    return {p.relative_to(root): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in root.rglob("*") if p.is_file()}


def assigned(name):
    return f"{name} | worker | fixture | high"


@pytest.fixture
def launch(settings_root, job_raw, tmp_path, scenario):
    """Exercise the config file, settings readers, engine, subprocess and gates together."""
    def run(lines, *, config=None, scenario_args=None):
        write(settings_root / "agents.txt", f"worker | fake | {FAKE}\n")
        put("\n".join(lines))
        scenario(**({"review_rounds_with_issue": 0} | (scenario_args or {})))
        path = write(tmp_path / "job.json", json.dumps({**job_raw, "preset": "preset-1", **(config or {})}))
        job = load_job(path, config_source="user")
        engine = Engine(job, tmp_path / "run")
        return engine.run(), engine.log.dir, job
    return run


def test_preset_files_and_missing_selection(tmp_path):
    assert presets.list_presets() == ([], [])
    assert not presets.presets_dir().exists()
    for n in range(1, 7):
        put("", f"preset-{n}")
    put("", "notes")
    write(presets.presets_dir() / "note.md", "")
    (presets.presets_dir() / "folder.txt").mkdir()
    assert presets.list_presets() == ([f"preset-{n}" for n in range(1, 6)], ["notes.txt", "preset-6.txt"])
    for bad in ("preset-6", "../preset-1", "preset-1.txt", None):
        with pytest.raises(presets.PresetError):
            presets.resolve_preset(bad, {})
    (presets.presets_dir() / "preset-3.txt").unlink()
    with pytest.raises(presets.PresetError, match="preset-3.txt"):
        presets.resolve_preset("preset-3", {})


def test_eight_preset_rows_resolve_against_local_profiles_and_tables(settings_root, job_raw):
    profile("codex", "config.toml")
    profile("claude", "settings.json")
    profile("claude-review", "settings.json")
    write(settings_root / "agents.txt", "# agent | cli | profile\n\nwriter | codex | codex\n"
          "reader | claude | claude\nalternate | claude | claude-review # review profile\n")
    write(settings_root / "models.txt", "Writing Choice | codex | fixture-a\n"
          "Precision | claude | fixture-b\nReader | claude | fixture-c\n"
          "Decision | claude | fixture-d\nQC Choice | codex | fixture-e\n"
          "Precision | codex | fixture-f # different mapping on this cli\n")
    put("builder | writer | Writing Choice | ultra\n"
        "accuracy_reviewer | writer | writing choice | ultra\n"
        "accuracy_reviewer | reader | Precision | medium\n"
        "accuracy_reviewer | alternate | Reader | ULTRACODE\n"
        "cold_reviewer | reader | Precision | max\n"
        "judge | reader | Decision | high\n"
        "qa_qc | writer | QC Choice | extra high\n"
        "orchestrator | reader | Decision | high\n")
    expected = [
        ("builder", "writer", "codex", "codex", "fixture-a", "ultra"),
        ("accuracy_reviewer", "writer", "codex", "codex", "fixture-a", "ultra"),
        ("accuracy_reviewer_n2", "reader", "claude", "claude", "fixture-b", "medium"),
        ("accuracy_reviewer_n3", "alternate", "claude", "claude-review", "fixture-c", ""),
        ("cold_reviewer", "reader", "claude", "claude", "fixture-b", "max"),
        ("judge", "reader", "claude", "claude", "fixture-d", "high"),
        ("qa_qc", "writer", "codex", "codex", "fixture-e", "xhigh"),
        ("orchestrator", "reader", "claude", "claude", "fixture-d", "high"),
    ]
    job = validate_job({**job_raw, "preset": "preset-1"})
    assert set(job.roles) == {row[0] for row in expected} | {"auditor"}
    for line, (name, agent, cli, prof, model, effort) in enumerate(expected, 1):
        r = job.roles[name]
        assert (r.seat, r.cli, r.extra["profile"], r.model, r.effort) == (f"{agent}-{name}", cli, prof, model, effort)
        assert "script" not in r.extra
        row = job.preset_report["roles"][name]
        assert (row["line"], row["source"]) == (line, f"preset-1 line {line}")
    assert job.roles["accuracy_reviewer_n3"].extra["ultracode"] is True
    assert job.roles["accuracy_reviewer_n2"].stage == "review"


def test_direct_profile_precedence_exact_cli_value_and_role_metadata(settings_root):
    profile("codex", "config.toml")
    write(settings_root / "agents.txt", f"codex | fake | {FAKE}\n")
    put("\n# a comment\nstyle_checker | codex | fixture.test:2 | X-HIGH # assignment\n"
        "researcher | | | # skip\nsource_checker | codex | fixture | high\n")
    extra = {"stage": "review", "receives": ["artifact"], "hands_off_to": "judge",
             "instruction": "check style", "sandbox": "read-only", "cutoff_seconds": 30,
             "setting_sources": "", "replacement": {"seat": "replacement"}}
    old = {**extra, "seat": "old", "cli": "fake", "script": "old", "profile": "old",
           "model": "old", "effort": "low", "ultracode": True}
    raw = {"roles": {"style_checker": old}}
    roles, report = presets.resolve_preset("preset-1", raw)
    assert roles["style_checker"] == {**extra, "seat": "codex-style_checker", "cli": "codex",
                                      "profile": "codex", "model": "fixture.test:2", "effort": "xhigh"}
    assert raw["roles"]["style_checker"] == old
    assert report["roles"]["style_checker"]["line"] == 3
    assert report["skipped"] == ["researcher"]
    assert {"researcher", "builder"} <= set(report["empty"])
    assert "researcher" not in roles and "source_checker" in roles


@pytest.mark.parametrize(("prior", "line", "reason"), [
    ("", "builder | codex | Missing Display | high", "model"),
    ("", "builder | absent | fixture | high", "agent"),
    ("", "builder | codex | fixture | very high", "effort"),
    ("", "builder | codex | fixture | h1gh", "effort"),
    ("", "builder | codex | fixture | high!", "effort"),
    ("", "builder | codex | fixture | ultracode", "ultracode"),
    ("", "builder | codex | | high", "partly filled"),
    ("", "builder | codex | fixture | # missing effort", "partly filled"),
    ("", "builder | codex | fixture", "four fields"),
    ("builder | | |", "builder | codex | fixture | low", "repeated"),
    ("", "extension | codex | fixture | high", "stage"),
])
def test_invalid_line_is_a_config_error_before_launch(prior, line, reason, tmp_path, job_raw):
    profile("codex", "config.toml")
    path = put(f"# header\n{prior}\n{line}\n")
    config = write(tmp_path / "job.json", json.dumps({**job_raw, "preset": "preset-1"}))
    with pytest.raises(ConfigError) as error:
        load_job(config)
    message = str(error.value)
    assert all(part in message for part in (path.name, "line 3", line, reason))
    run = tmp_path / "run"
    assert main(["run", "--config", str(config), "--run-dir", str(run)]) == 3
    assert message in (run / "ESCALATION.md").read_text(encoding="utf-8")
    assert message in read(run / "issue_ups.json")[-1]["reason"]
    assert not list((run / "calls").glob("*"))


@pytest.mark.parametrize(("filename", "line"), [
    ("models.txt", "Display | codex"),
    ("agents.txt", "reader | unknown | profile"),
    ("agents.txt", "reader | fake | # missing target"),
    ("models.txt", "Name | | value"),
])
def test_malformed_table_reports_its_line(settings_root, filename, line):
    put("# no role assignments needed to check the tables")
    write(settings_root / filename, "# header\n\n" + line)
    with pytest.raises(presets.PresetError) as error:
        presets.resolve_preset("preset-1", {})
    assert all(s in str(error.value) for s in (filename, "line 3", line))


def test_unique_aliases_after_sanitising(settings_root):
    write(settings_root / "agents.txt", f"a.b | fake | {FAKE}\na-b | fake | {FAKE}")
    put("style.check | a.b | Display A | high\nstyle-check | a-b | Display B | low")
    roles, _ = presets.resolve_preset("preset-1", {"roles": {
        "style.check": {"stage": "review"}, "style-check": {"stage": "review"}}})
    assert [r["seat"] for r in roles.values()] == ["a-b-style-check", "a-b-style-check-2"]
    assert roles["style.check"]["model"] == "Display A"


@pytest.mark.parametrize(("review_lines", "ran", "empty"), [
    ([assigned("accuracy_reviewer"), "cold_reviewer | | |"], ["accuracy_reviewer"], "cold_reviewer"),
    (["accuracy_reviewer | | |", assigned("accuracy_reviewer")], ["accuracy_reviewer_n2"], "accuracy_reviewer"),
    ([assigned("cold_reviewer")], ["cold_reviewer"], "accuracy_reviewer"),
])
def test_empty_primary_slot_with_an_assigned_reviewer(launch, review_lines, ran, empty):
    status, run, _ = launch([assigned("builder"), *review_lines, assigned("judge"), assigned("qa_qc")])
    assert status == "finished"
    review_set = read(run / "reviews/m1_r1_review_set.json")
    assert review_set["ran"] == ran and empty in review_set["not_run"]
    assert f"{empty} not run (empty in preset)" in (run / "process.md").read_text(encoding="utf-8")


def test_three_accuracy_reviews_reach_judge_each_round_and_cold_stays_cold(launch):
    lines = [assigned(n) for n in ("builder", "accuracy_reviewer", "accuracy_reviewer", "accuracy_reviewer",
                                   "cold_reviewer", "cold_reviewer", "judge", "qa_qc", "source_checker")]
    status, run, job = launch(lines, scenario_args={"review_rounds_with_issue": 1})
    assert status == "finished"
    names = ["accuracy_reviewer", "accuracy_reviewer_n2", "accuracy_reviewer_n3", "cold_reviewer", "cold_reviewer_n2"]
    for rnd in (1, 2):
        assert read(run / f"reviews/m1_r{rnd}_review_set.json") == {"ran": names, "not_run": []}
        judge_prompt = next((run / "calls").glob(f"m1_r{rnd}_judge_0_*.prompt.md")).read_text(encoding="utf-8")
        reviews = json.JSONDecoder().raw_decode(judge_prompt.split("===== REVIEWS (gate-validated) =====\n")[1].lstrip())[0]
        assert [r["role"] for r in reviews] == names
        for n, r in zip(names, reviews):
            seat = job.roles[n].seat
            review_path = run / f"reviews/m1_r{rnd}_{n}_{seat}.json"
            assert r == read(review_path)
            letter = "A" if n.startswith("accuracy") else "C"
            if rnd == 1:
                assert r["issues"][0]["id"] == f"{letter}-{seat}-1"
            prompt = (run / f"calls/m1_r{rnd}_{n}_0_{seat}.prompt.md").read_text(encoding="utf-8")
            assert prompt.startswith("You are the ACCURACY REVIEWER" if letter == "A" else "You are the COLD REVIEWER")
    assert not list((run / "calls").glob("*source_checker*"))


@pytest.mark.parametrize(("assignments", "reason"), [
    (["builder", "judge"], "blocked: no reviewer assigned"),
    (["builder", "judge", "accuracy_reviewer_2"], "blocked: no reviewer assigned"),
    (["builder", "judge", "cold_reviewer_2"], "blocked: no reviewer assigned"),
    (["builder", "judge", "accuracy_reviewer_2", "cold_reviewer_2"], PAIR_ONLY_REASON),
    (["judge", "cold_reviewer", "accuracy_reviewer_2", "cold_reviewer_2"], "blocked: builder not assigned"),
    (["builder", "cold_reviewer", "accuracy_reviewer_2", "cold_reviewer_2"], "blocked: judge not assigned"),
])
def test_empty_required_assignment_blocks_even_with_auditor_and_researcher(launch, assignments, reason):
    roles = [*assignments, "qa_qc", "auditor", "researcher"]
    status, run, _ = launch([assigned(n) for n in roles])
    assert status == "escalated"
    issue, = read(run / "issue_ups.json")
    assert (issue["kind"], issue["reason"], issue["milestone"], issue["round"]) == ("blocked", reason, None, 0)
    assert issue["t"] and issue["decision_needed"]
    lines = (run / "ESCALATION.md").read_text(encoding="utf-8").splitlines()
    assert [line for line in lines if line.startswith("**Failure:**")] == [f"**Failure:** {reason}"]
    process = (run / "process.md").read_text(encoding="utf-8").splitlines()
    assert [line.partition("ESCALATED: ")[2] for line in process if "ESCALATED: " in line] == [reason]
    assert (run / "roles_resolved.json").is_file()
    assert not list((run / "calls").glob("*"))


@pytest.mark.parametrize(("reviewers", "reason"), [
    ([], "blocked: no reviewer assigned"),
    (["accuracy_reviewer_2"], "blocked: no reviewer assigned"),
    (["cold_reviewer_2"], "blocked: no reviewer assigned"),
    (["accuracy_reviewer_2", "cold_reviewer_2"], PAIR_ONLY_REASON),
])
def test_direct_job_missing_reviewers(job_raw, reviewers, reason):
    roles = job_raw["roles"]
    del roles["accuracy_reviewer"], roles["cold_reviewer"]
    for name in reviewers:
        roles[name] = role(name)
    with pytest.raises(ConfigError) as error:
        validate_job(job_raw)
    assert str(error.value) == reason


def test_empty_orchestrator_auditor_researcher_sources_and_invocations(launch):
    lines = [assigned("builder"), "orchestrator | | |", "auditor | | |", "researcher | | |",
             assigned("accuracy_reviewer"), assigned("judge"), assigned("qa_qc")]
    status, run, job = launch(lines)
    assert status == "finished"
    assert (job.roles["orchestrator"].seat, job.roles["orchestrator"].cli) == ("engine", "internal")
    assert (job.roles["auditor"].seat, job.roles["auditor"].cli) == ("engine-audit", "internal")
    assert "researcher" not in job.roles
    assert "## Evidence files" in (run / "AUDIT.md").read_text(encoding="utf-8")
    calls = read(run / "tokens.json")
    assert not {"orchestrator", "auditor", "researcher"}.intersection(c["role"] for c in calls)
    resolved = read(run / "roles_resolved.json")
    assert resolved["preset_report"] == job.preset_report
    for number, line in enumerate(lines, 1):
        name = line.partition("|")[0].strip()
        assert resolved["preset_report"]["roles"][name]["source"] == f"preset-1 line {number}"
        if name in job.roles:
            r = job.roles[name]
            record = resolved["roles"][name]
            assert (record["source"], record["seat"], record["profile"], record["model"], record["effort"]) == (
                f"preset-1 line {number}", r.seat, r.cli, r.model, r.effort)
    prompts = list((run / "calls").glob("*.prompt.md"))
    assert len(prompts) == len(calls) == len(list((run / "calls").glob("*.argv.json")))
    for prompt in prompts:
        argv_file = prompt.with_name(prompt.name.removesuffix(".prompt.md") + ".argv.json")
        assert read(argv_file) == [sys.executable, "-I", str(FAKE.resolve())]


@pytest.mark.parametrize("needs_revision", [False, True])
def test_empty_builder_with_relative_supplied_artifact(launch, tmp_path, needs_revision):
    contents = b"# Supplied\r\nFUNCTION-ALPHA is present and documented in full here.\r\n"
    supplied = tmp_path / "input.md"
    supplied.write_bytes(contents)
    lines = ["builder | | |", assigned("accuracy_reviewer"), assigned("judge"), assigned("qa_qc")]
    status, run, _ = launch(lines, config={"artifact": "input.md"},
                            scenario_args={"review_rounds_with_issue": int(needs_revision)})
    assert (run / "artifacts/v1_a.md").read_bytes() == contents
    assert (run / "artifacts/v1.changes.md").read_text(encoding="utf-8") == f"supplied artifact {supplied}"
    assert not any(c["role"] == "builder" for c in read(run / "tokens.json"))
    if needs_revision:
        assert status == "escalated"
        issue = read(run / "issue_ups.json")[-1]
        assert (issue["reason"], issue["milestone"], issue["round"]) == ("blocked: builder not assigned", "m1", 2)
        assert not (run / "artifacts/v2_a.md").exists()
    else:
        assert status == "finished"
        assert read(run / "issue_ups.json") == []


def test_incomplete_assigned_review_set_escalates(launch):
    lines = [assigned(n) for n in ("builder", "accuracy_reviewer", "accuracy_reviewer", "judge", "qa_qc")]
    status, run, _ = launch(lines, scenario_args={"bad_review": True})
    assert status == "escalated"
    issue = read(run / "issue_ups.json")[-1]
    assert issue["kind"] == "escalation" and "accuracy_reviewer_n2" in issue["reason"]
    assert not list((run / "calls").glob("m1_r1_judge_*.prompt.md"))


@pytest.mark.parametrize("active", [False, True])
def test_bounded_fix_uses_every_active_accuracy_role(launch, active):
    lines = [assigned(n) for n in ("builder", "accuracy_reviewer", "accuracy_reviewer", "cold_reviewer",
                                   "accuracy_reviewer_2", "cold_reviewer_2", "judge", "qa_qc")]
    dc = {"enabled": active, "start_round": 2, "duration": {"type": "iterations", "n": 1}}
    status, run, _ = launch(lines, config={"double_check": dc, "qa_fix": True},
                            scenario_args={"qa_fail_first": True})
    assert status == "finished"
    prompt = next((run / "calls").glob("qafix_acceptance_*.prompt.md")).read_text(encoding="utf-8")
    reviews = json.JSONDecoder().raw_decode(prompt.split("===== FIX REVIEWS =====\n")[1].lstrip())[0]
    expected = ["accuracy_reviewer", "accuracy_reviewer_n2"]
    if active:
        expected.append("accuracy_reviewer_2")
    assert [r["role"] for r in reviews] == expected
    assert read(run / "double_check.json")["run_round"] == 2
    assert not list((run / "calls").glob("qafix_r1_cold*"))


def test_bounded_fix_without_accuracy_reviewer_finishes(launch):
    lines = [assigned(n) for n in ("builder", "cold_reviewer", "judge", "qa_qc")]
    status, run, _ = launch(lines, config={"qa_fix": True}, scenario_args={"qa_fail_first": True})
    assert status == "finished"
    digest = read(run / "audit_digest.json")
    assert digest["qa_fix"] == {"status": "skipped", "reason": "no accuracy reviewer assigned"}
    assert digest["run_rounds"] == 1 and digest["issue_ups"] == []
    assert not (run / "artifacts/v2_a.md").exists()


def test_settings_root_and_overridden_folder_are_read_only(settings_root, tmp_path, monkeypatch, job_raw, scenario):
    external = tmp_path / "other-presets"
    monkeypatch.setenv("TIKITAKA_PRESETS_DIR", str(external))
    write(settings_root / "agents.txt", f"worker | fake | {FAKE}")
    write(settings_root / "models.txt", "Display | codex | fixture")
    write(settings_root / "presets/preset-1.txt", "invalid if selected")
    write(settings_root / "sessions/example.json", "{}")
    put("\n".join(assigned(n) for n in ("builder", "cold_reviewer", "judge", "qa_qc")))
    put("ignored", "other")
    scenario(review_rounds_with_issue=0)
    before = (snapshot(settings_root), snapshot(external))
    job = validate_job({**job_raw, "preset": "preset-1"})
    assert Engine(job, tmp_path / "run").run() == "finished"
    assert (snapshot(settings_root), snapshot(external)) == before
    assert job.preset_report["ignored_files"] == ["other.txt"]


def test_default_presets_path_computed_only(monkeypatch):
    monkeypatch.delenv("TIKITAKA_PRESETS_DIR", raising=False)
    monkeypatch.delenv("TIKITAKA_SETTINGS_ROOT", raising=False)
    assert presets.presets_dir() == Path.home() / ".maxagent" / "tikitaka" / "presets"


def test_numbered_review_roles_in_job_config(job_raw, tmp_path, scenario):
    job_raw["roles"]["cold_reviewer_n10"] = role("extra")
    job = validate_job(job_raw)
    assert job.roles["cold_reviewer_n10"].stage == "review"
    assert not extension_roles(job, "review")
    scenario(review_rounds_with_issue=0)
    run = tmp_path / "run"
    assert Engine(job, run).run() == "finished"
    assert (run / "reviews/m1_r1_cold_reviewer_n10_extra.json").is_file()
    assert read(run / "roles_resolved.json")["roles"]["cold_reviewer_n10"]["source"] == "job config"


@pytest.mark.parametrize("name", ["accuracy_reviewer_n2", "cold_reviewer_n12", "accuracy_reviewer_3",
                                  "judge", "qa_qc", "auditor", "source_checker"])
def test_all_protected_codex_roles_require_read_only(name):
    with pytest.raises(preflight.PreflightError, match="read-only"):
        preflight.codex_sandbox_args(name, "workspace-write", platform="linux")


def test_conductor_review_letter_registration(monkeypatch):
    monkeypatch.setitem(gates.ROLE_LETTER, "accuracy_reviewer_3", "A")
    assert gates.review_letter("accuracy_reviewer_3") == "A"
    assert gates.review_letter("cold_reviewer_n17") == "C"


@pytest.mark.parametrize("cli", ["fake", "claude", "codex"])
def test_argv_is_recorded_before_subprocess_for_every_cli(cli, tmp_path, monkeypatch):
    prefix = tmp_path / "calls" / "seat"
    prompt = "Distinct stdin payload for this call."
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)
    monkeypatch.setattr(preflight.sys, "platform", "win32")
    seen = []

    def capture(argv, **kw):
        seen.append(list(argv))
        assert read(prefix.with_suffix(".argv.json")) == argv
        assert kw["input"] == prompt and all(prompt not in arg for arg in argv)
        assert list(Path(kw["cwd"]).iterdir()) == []
        return SimpleNamespace(returncode=0, stdout='{"result":"ok"}', stderr="")

    monkeypatch.setattr(seats.subprocess, "run", capture)
    r = Role("accuracy_reviewer_n2", "seat", cli, "fixture", "high", extra={"script": str(FAKE)})
    seats.run_seat(r, prompt, out_prefix=prefix, env={})
    assert len(seen) == 1
    if cli == "codex":
        assert 'windows.sandbox="mxc"' in seen[0]
        assert seen[0][seen[0].index("-s") + 1] == "read-only"
