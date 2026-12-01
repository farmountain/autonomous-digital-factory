"""ADF-50 live runner validation (no model calls)."""

from __future__ import annotations

import json

from adf.evaluation.benchmark import build_adf50
from adf.evaluation.live_runner import LivePlanRunner, validate_plan

TASK = build_adf50().tasks[0]


def plan(**overrides) -> str:
    payload = {
        "tasks": [
            {
                "id": "T1",
                "predecessors": [],
                "acceptance_criteria": [1, 2, 3],
                "evidence": "pytest output",
            }
        ]
    }
    payload.update(overrides)
    return json.dumps(payload)


def test_valid_plan_is_accepted():
    ok, reason = validate_plan(TASK, plan())
    assert ok is True and reason == "accepted"


def test_negative_cycle_and_missing_criterion_are_rejected():
    cycle = plan(
        tasks=[
            {
                "id": "T1",
                "predecessors": ["T2"],
                "acceptance_criteria": [1, 2],
                "evidence": "x",
            },
            {
                "id": "T2",
                "predecessors": ["T1"],
                "acceptance_criteria": [1, 2],
                "evidence": "y",
            },
        ]
    )
    assert validate_plan(TASK, cycle) == (False, "dependency cycle")

    uncovered = plan(
        tasks=[
            {
                "id": "T1",
                "predecessors": [],
                "acceptance_criteria": [1],
                "evidence": "x",
            }
        ]
    )
    ok, reason = validate_plan(TASK, uncovered)
    assert ok is False and "not covered" in reason


class FlakyClient:
    def __init__(self) -> None:
        self.calls = 0

    def run(self, prompt, cwd, *, max_turns=1):
        from adf.cec.live import SessionError, SessionResult

        self.calls += 1
        if self.calls == 1:
            raise SessionError("transport")
        return SessionResult("s", plan(), 0.0, False, 1, "fake")


def test_transport_failure_is_retried_within_budget(tmp_path):
    client = FlakyClient()
    runner = LivePlanRunner(client=client, cwd=tmp_path, max_session_retries=1)
    outcome = runner(TASK, arm=None)
    assert outcome.accepted is True
    assert client.calls == 2
    assert runner.records[0]["attempts"] == 2


def test_negative_unknown_predecessor_and_bad_json_are_rejected():
    unknown = plan(
        tasks=[
            {
                "id": "T1",
                "predecessors": ["T9"],
                "acceptance_criteria": [1, 2],
                "evidence": "x",
            }
        ]
    )
    assert validate_plan(TASK, unknown)[0] is False
    assert validate_plan(TASK, "no json here") == (
        False,
        "invalid-json: no JSON object in response",
    )
