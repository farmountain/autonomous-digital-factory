"""Model client behaviour, exercised with a fake executable (no network)."""

import json
import stat
from pathlib import Path

import pytest
from test_control_graph import SPEC

from adf.control.live_model import ClaudeCLIClient
from adf.control.planner import build_repair_prompt


def fake_cli(tmp_path: Path, body: str, exit_code: int = 0) -> Path:
    script = tmp_path / "fake-claude"
    script.write_text(f"#!/bin/sh\ncat <<'JSON'\n{body}\nJSON\nexit {exit_code}\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


def test_client_returns_text_cost_and_latency(tmp_path):
    path = fake_cli(
        tmp_path,
        json.dumps(
            {
                "result": '{"goal": "x"}',
                "total_cost_usd": 0.02,
                "is_error": False,
                "usage": {"input_tokens": 10},
            }
        ),
    )
    response = ClaudeCLIClient(executable=str(path), timeout=10).complete("hi")

    assert response.text == '{"goal": "x"}'
    assert response.cost_usd == 0.02
    assert response.usage == {"input_tokens": 10}
    assert response.latency_s >= 0


def test_client_raises_on_non_zero_exit(tmp_path):
    path = fake_cli(tmp_path, "{}", exit_code=3)

    with pytest.raises(RuntimeError, match="exited 3"):
        ClaudeCLIClient(executable=str(path), timeout=10).complete("hi")


def test_client_raises_when_the_model_reports_an_error(tmp_path):
    path = fake_cli(
        tmp_path,
        json.dumps({"result": "", "is_error": True, "subtype": "error_max_turns"}),
    )

    with pytest.raises(RuntimeError, match="model reported an error"):
        ClaudeCLIClient(executable=str(path), timeout=10).complete("hi")


def test_client_raises_on_unparseable_cli_output(tmp_path):
    path = fake_cli(tmp_path, "not json")

    with pytest.raises(json.JSONDecodeError):
        ClaudeCLIClient(executable=str(path), timeout=10).complete("hi")


def test_instruction_is_only_in_the_first_draft():
    first = build_repair_prompt(SPEC, 1, [], instruction="INJECTED-DEFECT")
    later = build_repair_prompt(SPEC, 2, [], instruction="INJECTED-DEFECT")

    assert "INJECTED-DEFECT" in first
    assert "INJECTED-DEFECT" not in later


def test_outcome_reports_readiness():
    from adf.control.planner import PlannerOutcome

    assert PlannerOutcome().ok is False
    assert PlannerOutcome(plan=None, error_code="X").ok is False
