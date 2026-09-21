"""Regression coverage for opt-in rejection of degenerate cron completions (#118367)."""

import json

import pytest

from cron.scheduler import _final_response_from_result


class _AIAgent:
    @staticmethod
    def _format_turn_completion_explanation(*_args, **_kwargs):
        return ""


def test_minimum_rejects_degenerate_text_but_preserves_silence_and_valid_reports():
    result = {"final_response": "🔍 **", "completed": True, "messages": []}

    with pytest.raises(RuntimeError, match=r"4 < 20 characters"):
        _final_response_from_result(result, "job1", "Morning brief", _AIAgent, 20)

    assert _final_response_from_result(
        {"final_response": "[SILENT]", "completed": True, "messages": []},
        "job1", "Morning brief", _AIAgent, 20,
    ) == "[SILENT]"
    assert _final_response_from_result(
        {"final_response": "A complete daily report", "completed": True, "messages": []},
        "job1", "Morning brief", _AIAgent, 20,
    ) == "A complete daily report"


def test_cronjob_tool_persists_updates_and_validates_minimum(tmp_path, monkeypatch):
    monkeypatch.setattr("cron.jobs.CRON_DIR", tmp_path / "cron")
    monkeypatch.setattr("cron.jobs.JOBS_FILE", tmp_path / "cron" / "jobs.json")
    monkeypatch.setattr("cron.jobs.OUTPUT_DIR", tmp_path / "cron" / "output")

    from tools.cronjob_tools import cronjob

    created = json.loads(cronjob(
        action="create", schedule="1h", prompt="Write a substantive report",
        min_response_chars=20,
    ))
    assert created["success"] is True
    assert created["job"]["min_response_chars"] == 20

    disabled = json.loads(cronjob(
        action="update", job_id=created["job_id"], min_response_chars=0,
    ))
    assert disabled["success"] is True
    assert "min_response_chars" not in disabled["job"]

    rejected = json.loads(cronjob(
        action="update", job_id=created["job_id"], min_response_chars=-1,
    ))
    assert rejected["success"] is False
    assert "non-negative integer" in rejected["error"]
