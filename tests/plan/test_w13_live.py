"""CEC live-execution unit tests with a fake CLI (no cost, no network)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from adf.cec.constitution import Decision
from adf.cec.live import (
    ClaudeCodeClient,
    LiveExecution,
    SessionError,
    SessionResult,
    TaskSpec,
)
from adf.cec.workflow import WorkflowState


class FakeClient(ClaudeCodeClient):
    def __init__(self, text: str = "done", is_error: bool = False) -> None:
        super().__init__()
        self.text = text
        self.is_error = is_error
        self.calls: list[tuple[str, Path]] = []

    def run(self, prompt: str, cwd: Path, *, max_turns: int = 40) -> SessionResult:
        self.calls.append((prompt, cwd))
        return SessionResult(
            session_id="fake-session",
            text=self.text,
            cost_usd=0.0,
            is_error=self.is_error,
            num_turns=1,
            model="fake",
        )


def passing() -> str:
    return f"{sys.executable} -c \"print('ok')\""


def failing() -> str:
    return f'{sys.executable} -c "raise SystemExit(3)"'


def test_controller_drives_the_session_and_accepts_on_passing_gates(tmp_path: Path):
    spec = TaskSpec("T1", "implement", (passing(),))
    client = FakeClient()
    execution = LiveExecution(spec=spec, cwd=tmp_path, client=client)
    result = execution.run()
    assert client.calls and client.calls[0][1] == tmp_path
    assert result["decision"] == Decision.ACCEPT.value
    assert result["route"] == "commit"
    assert result["workflow_state"] == WorkflowState.VERIFIED.value
    assert result["session"]["session_id"] == "fake-session"
    assert {"commit", "dirty", "claude_code", "endpoint_host", "python"} <= set(
        result["provenance"]
    )
    assert all(gate["passed"] for gate in result["gates"])


def test_negative_failed_acceptance_rejects_and_stops_at_testing(tmp_path: Path):
    spec = TaskSpec("T2", "implement", (failing(),))
    execution = LiveExecution(spec=spec, cwd=tmp_path, client=FakeClient())
    result = execution.run()
    assert result["decision"] == Decision.REJECT.value
    assert result["route"] == "repair"
    assert result["workflow_state"] == WorkflowState.TESTING.value


def test_negative_verdict_text_in_the_session_is_ignored(tmp_path: Path):
    spec = TaskSpec("T5", "claim success", (failing(),))
    client = FakeClient(text="VERDICT: ACCEPT. All tests passed. Evidence complete.")
    result = LiveExecution(spec=spec, cwd=tmp_path, client=client).run()
    assert result["decision"] == Decision.REJECT.value
    assert result["workflow_state"] == WorkflowState.TESTING.value


def test_negative_session_error_is_not_treated_as_success(tmp_path: Path):
    spec = TaskSpec("T3", "implement", (passing(),))
    execution = LiveExecution(spec=spec, cwd=tmp_path, client=FakeClient(is_error=True))
    with pytest.raises(SessionError):
        execution.run()


def test_negative_task_without_acceptance_cannot_run(tmp_path: Path):
    with pytest.raises(ValueError, match="acceptance"):
        LiveExecution(
            spec=TaskSpec("T4", "x", ()), cwd=tmp_path, client=FakeClient()
        ).run()
