"""Schema transport, validator retries and the read-only tool-seat route."""
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import FAKE, role

from tikitaka import access, gates, preflight, prompts, schemas, seats
from tikitaka.config import ConfigError, Role, load_job, validate_job
from tikitaka.engine import Engine


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def shapes():
    return [
        schemas.review("accuracy_reviewer_n3", "third"),
        schemas.verdict(),
        *(schemas.agreement(t) for t in gates.DECISION_TYPES),
        schemas.qa(0), schemas.qa(3), schemas.qa_fix_acceptance(), schemas.source_check("D-bld-1"),
    ]


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def review_reply(name="accuracy_reviewer", seat="acc"):
    return {
        "role": name, "seat": seat, "model": "fixture", "artifact_version": "v1", "verdict": "revise",
        "issues": [{"id": f"A-{seat}-1", "location": "section one", "problem": "missing requirement",
                    "evidence": "quoted text", "fix": "add the requirement", "severity": "major",
                    "fixable_in_loop": True}],
    }


def test_strict_schemas_and_context():
    for shape in shapes():
        assert shape["type"] == "object"
        for node in walk(shape):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False
                assert set(node["required"]) == set(node["properties"])
                assert len(node["required"]) == len(node["properties"])
    review = schemas.review("accuracy_reviewer_n3", "third")["properties"]
    assert review["role"]["const"] == "accuracy_reviewer_n3" and review["seat"]["const"] == "third"
    issue = review["issues"]["items"]["properties"]
    assert set(issue) == set(review_reply()["issues"][0])
    assert issue["severity"]["enum"] == list(gates.SEVERITIES)
    assert issue["fixable_in_loop"]["type"] == "boolean"
    verdict = schemas.verdict()["properties"]
    assert set(verdict["items"]["items"]["properties"]["fixable_override"]["type"]) == {"boolean", "null"}
    assert set(verdict["decisions"]["items"]["properties"]) == set(gates.DECISION_FIELDS)
    assert set(verdict["seat_rulings"]["items"]["properties"]) == {"role", "seat", "unsuitable", "reason"}
    for t in gates.DECISION_TYPES:
        assert schemas.agreement(t)["properties"]["type"]["const"] == t
    for count in (0, 1, 37):
        results = schemas.qa(count)["properties"]["results"]
        assert results["minItems"] == results["maxItems"] == count
        plain, classified = results["items"]["anyOf"]
        assert plain["properties"]["result"]["const"] == "pass" and "kind" not in plain["properties"]
        assert set(classified["properties"]["result"]["enum"]) == {"pass", "fail"}
        assert set(classified["properties"]["kind"]["enum"]) == {"real", "cosmetic"}
        assert "kind" in classified["required"]


def test_vendor_flags_and_windows_sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)
    monkeypatch.setattr(preflight.sys, "platform", "win32")
    target = tmp_path / "folder with spaces" / "review.md"
    role_ = Role("accuracy_reviewer", "acc", "codex", "fixture", "high")
    shape = schemas.review(role_.name, role_.seat)
    argv = seats.build_argv(role_, target, schema=shape)
    path = Path(argv[argv.index("--output-schema") + 1])
    assert path == target.with_suffix(".schema.json")
    assert read(path) == shape
    assert argv[-1] == "-"
    assert argv[argv.index("-o") + 1] == str(target)
    assert argv[argv.index("-s") + 1] == "read-only"
    assert argv[argv.index('windows.sandbox="mxc"') - 1] == "-c"

    role_.cli = "claude"
    argv = seats.build_argv(role_, target, schema=shape)
    encoded = argv[argv.index("--json-schema") + 1]
    assert encoded == json.dumps(shape, ensure_ascii=False, separators=(",", ":"))
    assert argv[argv.index("--tools") + 1] == ""
    assert "--allowedTools" not in argv and "--add-dir" not in argv


def test_largest_claude_schema_fits_windows_command_line(tmp_path, monkeypatch):
    exe = "C:\\Program Files\\" + "long installation folder\\" * 12 + "claude.exe"
    monkeypatch.setattr(preflight, "resolve_application", lambda _: exe)
    judge = Role("judge", "jdg", "claude", "fixture", "high")
    commands = [(shape["title"], seats.build_argv(judge, tmp_path / "out.md", schema=shape))
                for shape in shapes()]
    kind, largest = max(commands, key=lambda pair: len(subprocess.list2cmdline(pair[1])))
    assert kind == "verdict"
    assert largest[0] == exe and len(exe) > 260
    assert len(subprocess.list2cmdline(largest)) < preflight.ARGV_LIMIT
    preflight.check_argv(largest)


def test_codex_adapter_records_actual_launch_and_reads_final_file(tmp_path, monkeypatch):
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)
    monkeypatch.setattr(preflight.sys, "platform", "win32")
    role_ = Role("accuracy_reviewer", "acc", "codex", "fixture", "medium")
    prefix = tmp_path / "calls" / "probe_acc"
    reply = review_reply()
    shape = schemas.review(role_.name, role_.seat)
    env = access.worker_env(role_.name, [], {"PATH": "fixture", "GH_TOKEN": "private"})

    def invoke(argv, **kwargs):
        assert argv == read(prefix.with_suffix(".argv.json"))
        assert argv[-1] == "-" and kwargs["input"] == "probe prompt"
        assert "model_reasoning_effort=medium" in argv
        assert "GH_TOKEN" not in kwargs["env"] and not list(Path(kwargs["cwd"]).iterdir())
        assert 'windows.sandbox="mxc"' in argv and argv[argv.index("-s") + 1] == "read-only"
        assert read(Path(argv[argv.index("--output-schema") + 1])) == shape
        Path(argv[argv.index("-o") + 1]).write_text(json.dumps(reply), encoding="utf-8")
        return SimpleNamespace(stdout='{"usage":{"output_tokens":4}}\n', stderr="", returncode=0)

    monkeypatch.setattr(seats.subprocess, "run", invoke)
    result = seats.run_seat(role_, "probe prompt", out_prefix=prefix, env=env, schema=shape)
    assert result.tokens == 4
    assert gates.validate_review(gates.extract_json(result.text), role=role_.name, seat=role_.seat) == reply
    reply["issues"][0]["severity"] = "huge"
    broken = seats.run_seat(role_, "probe prompt", out_prefix=prefix, env=env, schema=shape)
    with pytest.raises(gates.GateError, match="severity"):
        gates.validate_review(gates.extract_json(broken.text), role=role_.name, seat=role_.seat)


def scripted_claude(tmp_path, monkeypatch, wrapper):
    script = tmp_path / "scripted_cli.py"
    script.write_text("import sys\nsys.stdin.read()\nprint(" + repr(json.dumps(wrapper)) + ")\n", encoding="utf-8")
    monkeypatch.setattr(seats, "build_argv", lambda r, out, schema=None: [sys.executable, "-I", str(script)])
    role_ = Role("accuracy_reviewer", "acc", "claude", "fixture")
    env = access.worker_env(role_.name, [])
    return seats.run_seat(role_, "review", out_prefix=tmp_path / "review", env=env,
                          schema=schemas.review(role_.name, role_.seat))


@pytest.mark.parametrize("fault", [None, "severity", "fixable", "role"])
def test_claude_structured_value_crosses_review_gate(tmp_path, monkeypatch, fault):
    reply = review_reply()
    if fault == "severity":
        reply["issues"][0]["severity"] = "huge"
    elif fault == "fixable":
        del reply["issues"][0]["fixable_in_loop"]
    elif fault == "role":
        reply["role"] = "cold_reviewer"
    wrapper = {"result": "", "structured_output": reply}
    result = scripted_claude(tmp_path, monkeypatch, wrapper)
    assert json.loads(result.text) == reply
    parsed = gates.extract_json(result.text)
    if fault:
        with pytest.raises(gates.GateError):
            gates.validate_review(parsed, role="accuracy_reviewer", seat="acc")
    else:
        assert gates.validate_review(parsed, role="accuracy_reviewer", seat="acc") == reply


@pytest.mark.parametrize("extra", [{}, {"structured_output": None}, {"structured_output": ["wrong type"]}])
def test_claude_result_fallback(tmp_path, monkeypatch, extra):
    reply = review_reply()
    text = "```json\n" + json.dumps(reply) + "\n```"
    result = scripted_claude(tmp_path, monkeypatch, {"result": text, **extra})
    assert result.text == text
    assert gates.validate_review(gates.extract_json(result.text), role="accuracy_reviewer", seat="acc") == reply


def test_tool_flags_and_job_relative_paths(job_raw, tmp_path, monkeypatch):
    folder = tmp_path / "job"
    folder.mkdir()
    for name in ("source one", "source two"):
        (folder / name).mkdir()
    job_raw["roles"]["accuracy_reviewer"] = {
        "seat": "reader", "cli": "claude", "model": "fixture", "effort": "low", "tools": ["Read", "Grep"],
        "setting_sources": "user", "read_dirs": ["source one", "source two"],
        "replacement": {"seat": "backup", "cli": "claude", "model": "fixture", "effort": "medium",
                        "tools": ["Glob"], "read_dirs": ["source two"]},
    }
    path = folder / "job.json"
    path.write_text(json.dumps(job_raw), encoding="utf-8")
    r = load_job(path).roles["accuracy_reviewer"]
    dirs = [str((folder / name).resolve()) for name in ("source one", "source two")]
    assert r.extra["read_dirs"] == dirs
    assert r.extra["replacement"]["read_dirs"] == [dirs[1]]
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)
    argv = seats.build_argv(r, tmp_path / "out.md")
    assert argv[argv.index("--effort") + 1] == "low"
    for flag in ("--tools", "--allowedTools"):
        i = argv.index(flag)
        assert argv[i + 1:i + 3] == ["Read", "Grep"]
        assert argv[i + 3].startswith("--")
    assert argv[argv.index("--add-dir") + 1:] == dirs
    assert argv[argv.index("--setting-sources") + 1] == "user"
    assert "--strict-mcp-config" in argv and "--no-session-persistence" in argv
    assert argv[argv.index("--output-format") + 1] == "json"


@pytest.mark.parametrize("bad", [
    ["TodoWrite"], ["Bash"], ["PowerShell"], ["Write"], ["Read", "Edit"], ["NotebookEdit"], ["--tools"], "Read", [None],
])
@pytest.mark.parametrize("ultracode", [False, True])
def test_refuse_unlisted_tools(bad, ultracode, tmp_path):
    r = Role("accuracy_reviewer", "acc", "claude", "fixture", "medium", extra={"tools": bad, "ultracode": ultracode})
    with pytest.raises(preflight.PreflightError, match="tool"):
        seats.build_argv(r, tmp_path / "out.md")


@pytest.mark.parametrize("tool", ["Agent", "Workflow"])
def test_ordinary_tool_seat_refuses_delegation(tool, tmp_path):
    r = Role("accuracy_reviewer", "acc", "claude", "fixture", "medium", extra={"tools": ["Read", tool]})
    with pytest.raises(preflight.PreflightError, match=f"tool {tool!r} is outside"):
        seats.build_argv(r, tmp_path / "out.md")


@pytest.mark.parametrize("name", ["builder", "judge", "qa_qc", "auditor", "researcher", "accuracy_reviewer_extension"])
@pytest.mark.parametrize("extra", [{"tools": ["Read"]}, {"ultracode": True}])
def test_tool_roles_restricted(name, extra, tmp_path):
    with pytest.raises(preflight.PreflightError, match="tool seats"):
        seats.build_argv(Role(name, "seat", "claude", extra=extra), tmp_path / "out.md")


def _assert_tool_flags(argv, expected):
    assert "--effort" not in argv
    for flag in ("--allowedTools", "--tools"):
        start = argv.index(flag) + 1
        assert argv[start:start + len(expected)] == expected
        assert argv[start + len(expected)].startswith("--")


@pytest.mark.parametrize("name", ["accuracy_reviewer", "cold_reviewer", "accuracy_reviewer_n2", "cold_reviewer_n3",
                                  "accuracy_reviewer_2", "cold_reviewer_2"])
def test_ultracode_reviewer_default_and_explicit_tools(monkeypatch, tmp_path, name):
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)
    for options, expected in (
        ({}, ["Read", "Glob", "Grep", "Agent", "Workflow"]),
        ({"tools": ["Read", "Agent", "Workflow"]}, ["Read", "Agent", "Workflow"]),
        ({"tools": ["Grep"]}, ["Grep"]),
        ({"tools": []}, [""]),
    ):
        r = Role(name, "reader", "claude", "fixture", "high", extra={"ultracode": True, **options})
        _assert_tool_flags(seats.build_argv(r, tmp_path / "out.md"), expected)
    with pytest.raises(preflight.PreflightError):
        seats.build_argv(Role(name, "reader", "codex", extra={"ultracode": True}), tmp_path / "out.md")


def test_ultracode_source_checker_default_and_explicit_tools(monkeypatch, tmp_path):
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)
    for options, expected in (({}, ["Read", "Glob", "Grep"]), ({"tools": ["Grep"]}, ["Grep"]), ({"tools": []}, [""])):
        r = Role("source_checker", "reader", "claude", "fixture", extra={"ultracode": True, **options})
        _assert_tool_flags(seats.build_argv(r, tmp_path / "out.md"), expected)
    with pytest.raises(preflight.PreflightError):
        seats.build_argv(Role("source_checker", "reader", "codex", extra={"ultracode": True}), tmp_path / "out.md")


@pytest.mark.parametrize("tool", ["Agent", "Workflow"])
def test_ultracode_source_checker_refuses_delegation(tool, tmp_path):
    r = Role("source_checker", "reader", "claude", "fixture", extra={"ultracode": True, "tools": [tool]})
    with pytest.raises(preflight.PreflightError, match=f"tool {tool!r} is outside"):
        seats.build_argv(r, tmp_path / "out.md")


@pytest.mark.parametrize(("name", "options", "expected", "multi"), [
    ("accuracy_reviewer", {}, ["Read", "Glob", "Grep", "Agent", "Workflow"], True),
    ("accuracy_reviewer", {"read_dirs": ["granted material"]}, ["Read", "Glob", "Grep", "Agent", "Workflow"], True),
    ("accuracy_reviewer", {"tools": ["Grep"]}, ["Grep"], False),
    ("accuracy_reviewer", {"tools": []}, [""], False),
    ("accuracy_reviewer", {"tools": ["Agent"]}, ["Agent"], False),
    ("source_checker", {}, ["Read", "Glob", "Grep"], False),
])
def test_ultracode_prompt_matches_argv(name, options, expected, multi, tmp_path, monkeypatch):
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)
    prefix = tmp_path / "seat"
    if "read_dirs" in options:
        folder = tmp_path / options["read_dirs"][0]
        folder.mkdir()
        options = {**options, "read_dirs": [str(folder)]}
    r = Role(name, "reader", "claude", "fixture", extra={"ultracode": True, **options})

    def capture(argv, **kwargs):
        _assert_tool_flags(argv, expected)
        assert read(prefix.with_suffix(".argv.json")) == argv
        actual = kwargs["input"]
        assert prefix.with_suffix(".prompt.md").read_text(encoding="utf-8") == actual
        if multi:
            assert actual == prompts.ULTRACODE_PREFIX + "check"
            assert "Use the Workflow tool" in actual and "this seat's own model" in actual
            assert "Omit the model argument" in actual and "no agent type with its own model" in actual
            if "read_dirs" in options:
                assert "Agents may also read any directory granted to this seat with Read, Glob and Grep." in actual
                assert argv[argv.index("--add-dir") + 1:] == [str(folder.resolve())]
        else:
            assert actual == prompts.ULTRACODE_DIRECT_PREFIX + "check"
            assert "Conduct the review directly" in actual and "Workflow" not in actual
        return SimpleNamespace(returncode=0, stdout='{"result":"ok"}', stderr="")

    monkeypatch.setattr(seats.subprocess, "run", capture)
    assert seats.run_seat(r, "check", out_prefix=prefix, env={}).returncode == 0


def test_source_checker_needs_a_way_to_check(job_raw):
    job_raw["roles"]["source_checker"] = {"seat": "src", "cli": "claude"}
    assert not validate_job(job_raw).can_check_sources
    job_raw["roles"]["source_checker"]["tools"] = ["Read"]
    assert validate_job(job_raw).can_check_sources


@pytest.mark.parametrize("key", ["structured_output", "qa_fix"])
def test_non_boolean_switch_rejected(job_raw, key):
    with pytest.raises(ConfigError, match=key):
        validate_job({**job_raw, key: "false"})


@pytest.mark.parametrize("switch", ["default", True, False])
def test_engine_records_schema_for_each_call_kind(job_raw, tmp_path, scenario, switch):
    if switch == "default":
        job_raw.pop("structured_output", None)
    else:
        job_raw["structured_output"] = switch
    job_raw["qa_fix"] = True
    job_raw["roles"]["source_checker"] = role("src", tools=["Read"])
    job_raw["roles"]["researcher"] = role("research")
    job_raw["roles"]["editor"] = role("edit", stage="review")
    decision = {
        "id": "D-bld-1", "by": "builder", "matter": "Check the required function",
        "could_issue_up": True, "authority": "inside", "intent": "write the artifact",
        "importance": "low", "material_uncertainty": False,
        "checks": [{"kind": "memory", "what": "recalled the name"}], "test_infeasible_reason": "",
        "route": "proceed", "reason": "Check the specification",
    }
    source = {"kind": "source", "what": "read the requirement", "where": "spec.md", "result": "found it"}
    scenario(builder_decisions=[decision], source_reply={"id": decision["id"], "confirmed": True,
             "checks": [source], "reason": "found the requirement"}, review_rounds_with_issue=0, qa_fail_first=True)
    run = tmp_path / "run"
    engine = Engine(validate_job(job_raw), run)
    assert engine.job.structured_output is (switch is not False)
    engine.consult("plan", "Check the plan")
    assert engine.run() == "finished"
    expected = {
        "consult_1_jdg": None,
        "research_research": None,
        "agree_plan_approval_0_jdg": "agreement",
        "m1_r1_build_bld": None,
        "m1_r1_source_check_1_0_src": "source_check",
        "m1_r1_accuracy_reviewer_0_acc": "review",
        "m1_r1_cold_reviewer_0_cold": "review",
        "ext_review_editor_edit": None,
        "m1_r1_judge_0_jdg": "verdict",
        "agree_milestone_m1_0_jdg": "agreement",
        "qa_0_qa": "qa",
        "qafix_r1_build_bld": None,
        "qafix_r1_accuracy_reviewer_0_acc": "review",
        "qafix_acceptance_jdg": "qa_fix_acceptance",
        "agree_finish_0_jdg": "agreement",
        "audit_aud": None,
    }
    argv = [sys.executable, "-I", str(FAKE.resolve())]
    records = {p.name.removesuffix(".argv.json"): read(p) for p in (run / "calls").glob("*.argv.json")}
    assert set(records) == set(expected)
    for tag, kind in expected.items():
        if switch is not False and kind is not None:
            assert records[tag] == {"argv": argv, "schema": kind}
        else:
            assert records[tag] == argv
    assert len(list((run / "calls").glob("*.seatlog.json"))) == 1
    process = (run / "process.md").read_text(encoding="utf-8")
    assert "tool seat src m1_r1_source_check_1_0:" in process
    assert "ultracode unconfirmed" not in process


def test_third_tool_reviewer_retries_logs_and_reaches_judge(job_raw, tmp_path, scenario):
    script = tmp_path / "third_reviewer.py"
    name = "accuracy_reviewer_n3"
    reply = review_reply(name, "third")
    wrapper = {
        "result": "unstructured fallback must not reach the judge",
        "structured_output": reply,
        "num_turns": 5,
        "modelUsage": {"primary": {"outputTokens": 17}, "assistant": {"outputTokens": 31}},
        "usage": {"input_tokens": 20, "output_tokens": 12},
        "origin": {"kind": "task-notification"},
        "total_cost_usd": 0.125,
    }
    script.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "prompt = sys.stdin.read()\n"
        "assert prompt.startswith('ultracode\\n\\n')\n"
        "assert not list(Path.cwd().iterdir())\n"
        f"response = json.loads({json.dumps(wrapper)!r})\n"
        "marker = Path(__file__).with_suffix('.seen')\n"
        "if not marker.exists():\n"
        "    marker.touch()\n"
        "    response['structured_output']['issues'][0]['severity'] = 'huge'\n"
        "print(json.dumps(response))\n",
        encoding="utf-8",
    )
    scenario(review_rounds_with_issue=0)
    job_raw["structured_output"] = True
    job_raw["max_iterations"] = 1
    job_raw["roles"]["accuracy_reviewer_n2"] = role("second")
    job_raw["roles"][name] = role("third", script=str(script), ultracode=True)
    run = tmp_path / "run"
    assert Engine(validate_job(job_raw), run).run() == "finished"
    process = (run / "process.md").read_text(encoding="utf-8")
    assert process.count(f"gate REJECT review {name}/third") == 1
    assert process.count(f"gate PASS review {name}/third") == 1
    tool_lines = [line for line in process.splitlines() if "tool seat third " in line]
    assert len(tool_lines) == 2
    for attempt in range(2):
        tag = f"m1_r1_{name}_{attempt}"
        prefix = run / "calls" / f"{tag}_third"
        assert prefix.with_suffix(".prompt.md").read_text(encoding="utf-8").startswith(
            prompts.ULTRACODE_PREFIX + "You are the ACCURACY REVIEWER")
        metadata = read(prefix.with_suffix(".seatlog.json"))
        assert metadata == {
            "argv": [sys.executable, "-I", str(script.resolve())],
            **{key: wrapper[key] for key in ("num_turns", "modelUsage", "origin", "total_cost_usd")},
            "usage": {"output_tokens": 12},
        }
        assert read(prefix.with_suffix(".argv.json")) == {"argv": metadata["argv"], "schema": "review"}
        assert tool_lines[attempt].endswith(
            f'tool seat third {tag}: turns 5, models ["primary", "assistant"], '
            'final turn origin task-notification, ultracode unconfirmed')
    judge = (run / "calls/m1_r1_judge_0_jdg.prompt.md").read_text(encoding="utf-8")
    section = judge.split("===== REVIEWS (gate-validated) =====\n", 1)[1].lstrip()
    delivered = json.JSONDecoder().raw_decode(section)[0]
    assert [r["seat"] for r in delivered] == ["acc", "second", "third", "cold"]
    third = delivered[2]
    assert third == reply == read(run / f"reviews/m1_r1_{name}_third.json")
    assert third["issues"][0]["id"] == "A-third-1"
    assert "unstructured fallback" not in section


@pytest.mark.parametrize(("tools", "counts", "status"), [
    (["Agent"], {"primary": 17, "secondary": 3}, "escalated"),
    (["Workflow"], {"primary": 17, "secondary": 0}, "finished"),
    (["Workflow"], {}, "finished"),
    (["Read", "Glob", "Grep"], {"primary": 17, "secondary": 3}, "finished"),
])
def test_delegating_review_checks_output_models(job_raw, tmp_path, monkeypatch, scenario, tools, counts, status):
    name = "accuracy_reviewer"
    job_raw["structured_output"] = True
    job_raw["roles"][name] = {"seat": "acc", "cli": "claude", "model": "primary", "ultracode": True, "tools": tools}
    reply = {**review_reply(), "issues": [], "verdict": "approve"}
    usage = {model: {"outputTokens": n} for model, n in counts.items()}
    envelope = {"structured_output": reply, "modelUsage": usage}
    script = tmp_path / "review.py"
    script.write_text("import sys\nsys.stdin.read()\nprint(" + repr(json.dumps(envelope)) + ")\n", encoding="utf-8")
    build_argv = seats.build_argv

    def scripted_argv(assignment, out, schema=None):
        if assignment.cli == "claude":
            return [sys.executable, "-I", str(script)]
        return build_argv(assignment, out, schema=schema)

    monkeypatch.setattr(seats, "build_argv", scripted_argv)
    scenario(review_rounds_with_issue=0)
    run = tmp_path / "run"
    assert Engine(validate_job(job_raw), run, check_tools=False).run() == status
    logs = sorted((run / "calls").glob(f"m1_r1_{name}_*_acc.seatlog.json"))
    assert len(logs) == (3 if status == "escalated" else 1)
    assert all(read(path)["modelUsage"] == usage for path in logs)
    process = (run / "process.md").read_text(encoding="utf-8")
    if status == "escalated":
        for attempt in (1, 2, 3):
            assert (f"gate REJECT review {name}/acc attempt {attempt}: "
                    "output from models ['primary', 'secondary']; one assigned model expected") in process
        assert "incomplete review set" in process
        assert not list((run / "calls").glob("m1_r1_judge_*"))
    else:
        assert f"gate PASS review {name}/acc" in process
        assert read(run / f"reviews/m1_r1_{name}_acc.json") == reply
        assert ("models not reported" in process) == (not counts)


def test_timeout_still_records_tool_call(tmp_path, monkeypatch):
    role_ = Role("accuracy_reviewer", "acc", "claude", "fixture",
                 extra={"ultracode": True, "cutoff_seconds": 1})
    monkeypatch.setattr(preflight, "resolve_application", lambda name: name)

    def timeout(argv, **kwargs):
        assert kwargs["input"] == prompts.ULTRACODE_PREFIX + "check"
        raise subprocess.TimeoutExpired(argv, 1)

    monkeypatch.setattr(seats.subprocess, "run", timeout)
    result = seats.run_seat(role_, prompts.ULTRACODE_PREFIX + "check", out_prefix=tmp_path / "retry_acc",
                            env=access.worker_env(role_.name, [], dict(os.environ)))
    assert result.incomplete
    assert read(tmp_path / "retry_acc.seatlog.json")["num_turns"] is None
    assert "tool seat acc retry: turns unknown, models [], ultracode unconfirmed" in (
        tmp_path / "process.md").read_text(encoding="utf-8")
