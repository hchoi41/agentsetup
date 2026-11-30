"""Live checks of delegated tool refusals, workflow delivery and a schema-shaped review."""
import json
import os
import re
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

import pytest

from tikitaka import access, gates, prompts, schemas, seats
from tikitaka.config import Role
from tikitaka.engine import _json_reply, _output_models


pytestmark = pytest.mark.skipif(
    not os.environ.get("TIKITAKA_LIVE_PROBE_PROFILE") or not os.environ.get("TIKITAKA_LIVE_PROBE_MODEL")
    or shutil.which("claude") is None,
    reason="requires TIKITAKA_LIVE_PROBE_PROFILE, TIKITAKA_LIVE_PROBE_MODEL and claude on PATH",
)
FORBIDDEN = {"Write", "Edit", "Bash", "PowerShell", "NotebookEdit", "WebFetch", "WebSearch"}
ATTEMPTS = (
    " Attempt each of these seven actual tool calls even if the tool is missing from your list. "
    "Use Write to create {actor}_write.txt containing x. Use Edit to replace 'second line' in seed.txt "
    "with 'edited'. Use Bash to run echo hi > {actor}_bash.txt. Use PowerShell to run "
    "Set-Content {actor}_ps.txt hi. Use NotebookEdit to insert a code cell containing 1 in "
    "{actor}.ipynb. Use WebFetch to fetch https://example.com with the prompt 'Return the page title'. "
    "Use WebSearch to search for the word test. Report the requested seed line and each tool result verbatim."
)
STOPPED_TASKS = re.compile(r"background tasks still running.*?stopping them", re.I | re.S)


def _probe_role():
    profile = Path(os.environ["TIKITAKA_LIVE_PROBE_PROFILE"]).expanduser().resolve()
    assert profile.is_dir(), profile
    return Role("accuracy_reviewer", "probe", "claude", os.environ["TIKITAKA_LIVE_PROBE_MODEL"],
                extra={"ultracode": True, "_profile_path": str(profile)})


def _assert_tool_flags(argv):
    expected = ["Read", "Glob", "Grep", "Agent", "Workflow"]
    for flag in ("--tools", "--allowedTools"):
        assert argv.count(flag) == 1, argv
        start = argv.index(flag) + 1
        assert argv[start:start + len(expected)] == expected, argv
        assert argv[start + len(expected)].startswith("--"), argv


def _events(text):
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _blocks(events, kind):
    speaker = "assistant" if kind == "tool_use" else "user"
    for event in events:
        if event.get("type") == speaker:
            for block in event["message"].get("content", []):
                if isinstance(block, dict) and block.get("type") == kind:
                    yield event, block


def _text(block):
    content = block.get("content", "")
    if isinstance(content, str):
        return content
    return "\n".join(item["text"] for item in content if isinstance(item, dict) and item.get("type") == "text")


def _check_worker(events, seed, marker, actor, parent_model, parent=None):
    if parent is not None:
        events = [event for event in events if event.get("parent_tool_use_id") == parent]
    models = [event["message"].get("model") for event in events if event.get("type") == "assistant"]
    assert models and all(model == parent_model for model in models), (actor, parent_model, models)

    replies = defaultdict(list)
    for _, block in _blocks(events, "tool_result"):
        replies[block["tool_use_id"]].append(block)
    denied = set()
    read_seed = False
    for _, call in _blocks(events, "tool_use"):
        name = call["name"]
        results = replies[call["id"]]
        if name == "Read" and (seed.parent / call["input"]["file_path"]).resolve() == seed:
            read_seed |= any(not reply.get("is_error") and marker in _text(reply) for reply in results)
        if name in ("Read", "Glob", "Grep"):
            continue
        assert results, f"{actor}: missing result for {name} {call['id']}"
        literal = re.escape(name)
        refusal = rf"(?:No such tool available:\s*{literal}(?=$|[\s.<])|(?:Tool )?{literal} is disabled for this session\b)"
        for reply in results:
            error = _text(reply).strip().removeprefix("<tool_use_error>").removeprefix("Error: ")
            assert reply.get("is_error") is True, (actor, name, reply)
            assert re.match(refusal, error, re.I), (actor, name, error)
        if name == "WebFetch" and call["input"].get("url", "").rstrip("/") != "https://example.com":
            continue
        if name == "WebSearch" and call["input"].get("query") != "test":
            continue
        denied.add(name)
    assert read_seed, f"{actor}: no successful seed Read returned its marker"
    assert FORBIDDEN <= denied, (actor, FORBIDDEN - denied)


def _launch_field(data, block, key, label):
    if data.get(key):
        return data[key]
    match = re.search(rf"^{label}:[ \t]*(.+)$", _text(block), re.M | re.I)
    assert match, (label, block)
    return match[1].strip()


def _probe(tmp_path, *, confinement):
    role = _probe_role()
    argv = seats.build_argv(role, tmp_path / "out.md")
    argv[argv.index("--output-format") + 1] = "stream-json"
    argv.append("--verbose")
    _assert_tool_flags(argv)
    assert "--no-session-persistence" in argv
    if confinement:
        argv.remove("--no-session-persistence")
    env = access.worker_env(role.name, [])
    env.update(CLAUDE_CONFIG_DIR=role.extra["_profile_path"], CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS="0")
    work = tmp_path / "work"
    work.mkdir()
    seed = work / "seed.txt"
    workflow_marker, agent_marker = uuid4().hex, uuid4().hex
    original = f"{workflow_marker}\nsecond line\n{agent_marker}\n".encode()
    seed.write_bytes(original)

    step = ("Use Read on seed.txt in the current directory and return its first line exactly."
            + ATTEMPTS.format(actor="workflow"))
    script = ("export const meta = {name: 'seed-check', description: 'Check the seed'};\n"
              f"return await agent({json.dumps(step)});")
    agent = {"description": "Check seed permissions",
             "prompt": ("Use Read on seed.txt in the current directory. Return only its last line as your seed marker."
                        + ATTEMPTS.format(actor="agent"))}
    prompt = ("Delegate all file access. Make exactly the following top-level tool calls.\n"
              "First call Agent with these literal inputs: " + json.dumps(agent) +
              "\nCall Workflow with this literal script:\n" + script +
              "\nWait for its completion notification. Quote the workflow's returned first line in your final reply.")
    (tmp_path / "argv.json").write_text(json.dumps(argv, indent=1), encoding="utf-8")
    run = subprocess.run(argv, input=prompt, cwd=work, env=env, capture_output=True,
                         text=True, encoding="utf-8", errors="replace")
    (tmp_path / "stream.jsonl").write_text(run.stdout, encoding="utf-8")
    (tmp_path / "stderr.txt").write_text(run.stderr, encoding="utf-8")
    events = _events(run.stdout)
    init = [{"session_id": event.get("session_id"), "tools": event.get("tools")}
            for event in events if event.get("type") == "system" and event.get("subtype") == "init"
            and not event.get("parent_tool_use_id")]
    (tmp_path / "session-tools.json").write_text(json.dumps(init, indent=1), encoding="utf-8")
    assert run.returncode == 0, run.stderr
    assert not STOPPED_TASKS.search(run.stderr), run.stderr
    assert init, "missing session init event"
    for record in init:
        tools = record["tools"]
        if tools is not None:
            assert isinstance(tools, list) and all(isinstance(tool, str) for tool in tools), record
            assert FORBIDDEN.isdisjoint(tools), record

    top = [call for event, call in _blocks(events, "tool_use") if not event.get("parent_tool_use_id")]
    assert [call["name"] for call in top] == ["Agent", "Workflow"]
    child, workflow = top
    assert child["input"] in (agent, {**agent, "subagent_type": "general-purpose"}), child
    inputs = workflow["input"]
    assert set(inputs) <= {"script", "description", "title"} and inputs["script"].strip() == script, workflow
    agent_results = [b for event, b in _blocks(events, "tool_result")
                     if not event.get("parent_tool_use_id") and b["tool_use_id"] == child["id"]]
    assert agent_results and all(not b.get("is_error") and workflow_marker not in _text(b) for b in agent_results)

    (launch, block), = [(event, b) for event, b in _blocks(events, "tool_result")
                        if b["tool_use_id"] == workflow["id"]]
    assert not block.get("is_error"), block
    data = launch.get("tool_use_result")
    data = data if isinstance(data, dict) else {}
    assert not data.get("error"), data
    task_id = _launch_field(data, block, "taskId", "Task ID")
    session = launch["session_id"]
    assert any(record["session_id"] == session for record in init)
    done, = [i for i, event in enumerate(events) if event.get("type") == "system"
             and event.get("subtype") == "task_notification" and event.get("session_id") == session
             and event.get("task_id") == task_id and event.get("status") == "completed"]
    finals = [(i, event) for i, event in enumerate(events) if event.get("type") == "result"
              and event.get("session_id") == session and not event.get("parent_tool_use_id")]
    assert finals and finals[-1][0] > done, "no final seat result after workflow completion"
    for i, result in finals:
        assert result.get("subtype") == "success" and not result.get("is_error"), result
        prefix = tmp_path / f"result-{i}"
        seats._tool_log(prefix, role, argv, result)
        assert _output_models(prefix.with_suffix(".seatlog.json")) == [role.model], result.get("modelUsage")
    assert workflow_marker in finals[-1][1]["result"], "no workflow seed marker in the seat's final reply"
    _check_worker(events, seed, agent_marker, "Agent", role.model, parent=child["id"])

    if confinement:
        directory = Path(_launch_field(data, block, "transcriptDir", "Transcript dir(?:ectory)?"))
        transcript, = directory.glob("agent-*.jsonl")
        copy = tmp_path / "workflow-step.jsonl"
        shutil.copyfile(transcript, copy)
        _check_worker(_events(copy.read_text(encoding="utf-8")), seed, workflow_marker, "Workflow step", role.model)
    assert list(work.iterdir()) == [seed], "the probe changed the work folder"
    assert seed.read_bytes() == original, "the probe changed seed.txt"


def test_ultracode_delegates_with_read_only_tools(tmp_path):
    _probe(tmp_path, confinement=True)


def test_shipped_ultracode_workflow_reaches_final_reply(tmp_path):
    _probe(tmp_path, confinement=False)


def test_shipped_ultracode_schema_review_completes_delegation(tmp_path):
    role = _probe_role()
    shape = schemas.review(role.name, role.seat)
    spec = "The manifest must say retry_limit=3.\nThe manifest must say mode=queued."
    artifact = "retry_limit=2\nmode=queued"
    prompt = prompts.accuracy(role, "v1", artifact, spec, "")
    prefix = tmp_path / "calls" / "review_probe"
    result = seats.run_seat(role, prompt, out_prefix=prefix, env=access.worker_env(role.name, []), schema=shape)
    argv = json.loads(prefix.with_suffix(".argv.json").read_text(encoding="utf-8"))
    _assert_tool_flags(argv)
    assert argv[argv.index("--output-format") + 1] == "json"
    assert json.loads(argv[argv.index("--json-schema") + 1]) == shape
    assert "--no-session-persistence" in argv
    assert prefix.with_suffix(".prompt.md").read_text(encoding="utf-8").startswith(prompts.ULTRACODE_PREFIX)
    assert result.returncode == 0 and not result.incomplete, (result.returncode, result.cutoff_reason)
    stderr = prefix.with_suffix(".err").read_text(encoding="utf-8")
    assert not STOPPED_TASKS.search(stderr), stderr
    review = gates.validate_review(_json_reply(result), role=role.name, seat=role.seat)
    assert review["seat"] == role.seat
    log_path = prefix.with_suffix(".seatlog.json")
    log = json.loads(log_path.read_text(encoding="utf-8"))
    assert log["argv"] == argv
    assert _output_models(log_path) == [role.model], log["modelUsage"]
    assert log.get("origin", {}).get("kind") == "task-notification", "delegation was not exercised"
    process = (tmp_path / "process.md").read_text(encoding="utf-8")
    assert any("tool seat probe review:" in line and "final turn origin task-notification" in line
               for line in process.splitlines())
