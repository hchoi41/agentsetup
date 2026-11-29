"""Model requirements for primary and replacement seats at launch."""
import json
from unittest.mock import Mock

import pytest

from tikitaka import __main__ as cli
from tikitaka.engine import Engine


def run_config(job_raw, tmp_path):
    config = tmp_path / "job.json"
    config.write_text(json.dumps(job_raw), encoding="utf-8")
    run = tmp_path / "run"
    return cli.main(["run", "--config", str(config), "--run-dir", str(run)]), run


@pytest.mark.parametrize(("vendor", "fields", "replacement"), [
    ("claude", {}, False),
    ("codex", {"model": " \t"}, False),
    ("codex", {}, True),
    ("claude", {"model": ""}, True),
    ("claude", {"model": None}, False),
])
def test_missing_model_blocks_before_any_call(job_raw, tmp_path, monkeypatch, vendor, fields, replacement):
    name = "accuracy_reviewer"
    seat = {"seat": "reader", "cli": vendor, **fields}
    if replacement:
        job_raw["roles"][name].update(model="primary-model", replacement=seat)
    else:
        job_raw["roles"][name] = seat

    profile_check = Mock(return_value=3)
    call = Mock(side_effect=AssertionError("unexpected seat call"))
    monkeypatch.setattr(cli, "_check_profiles", profile_check)
    monkeypatch.setattr(Engine, "_call", call)
    rc, run = run_config(job_raw, tmp_path)

    assert rc == 3
    profile_check.assert_not_called()
    call.assert_not_called()
    assert not list((run / "calls").glob("*"))
    assert json.loads((run / "audit_digest.json").read_text(encoding="utf-8"))["status"] == "escalated"
    reason = f"blocked: {name} has no model (the preset or job input must supply it)"
    issue, = json.loads((run / "issue_ups.json").read_text(encoding="utf-8"))
    assert (issue["kind"], issue["reason"], issue["milestone"], issue["round"]) == ("blocked", reason, None, 0)
    assert f"**Failure:** {reason}" in (run / "ESCALATION.md").read_text(encoding="utf-8")


def test_fake_seat_without_model_runs(job_raw, tmp_path, scenario):
    builder = job_raw["roles"]["builder"]
    builder.pop("model", None)
    scenario(review_rounds_with_issue=0)
    rc, run = run_config(job_raw, tmp_path)
    assert rc == 0
    assert (run / "calls" / f"m1_r1_build_{builder['seat']}.argv.json").is_file()
