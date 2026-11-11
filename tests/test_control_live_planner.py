"""W4-V2: live planner inside the control plane, with a fake provider."""

import json

import pytest
from test_control_graph import SPEC, cycle_plan, valid_plan

from adf.control.graph import ControlPlane, approval_for
from adf.control.ledger import EffectLedger
from adf.control.live_model import ModelResponse
from adf.control.planner import LivePlanner, build_repair_prompt, prompt_digest
from adf.control.state import Phase, initial_state
from adf.planning.delta import canonical_plan_digest


class FakeClient:
    provider = "fake"

    def __init__(self, responses=None, error: Exception | None = None) -> None:
        self.responses = list(responses or [])
        self.error = error
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> ModelResponse:
        self.prompts.append(prompt)

        if self.error is not None:
            raise self.error

        if self.responses:
            self.last = self.responses.pop(0)

        if getattr(self, "last", None) is None:
            raise RuntimeError("no queued response")

        return ModelResponse(text=self.last, cost_usd=0.01, latency_s=0.5)


def payload(plan) -> str:
    return "```json\n" + json.dumps(plan.model_dump(mode="json")) + "\n```"


def run_live(client, approval=None, max_retries=2):
    ledger = EffectLedger()
    cp = ControlPlane(
        SPEC, LivePlanner(client, model="fake-model"), ledger, max_retries=max_retries
    )
    out = cp.build().invoke(
        initial_state("RUN-LIVE", SPEC.digest, SPEC.goal.statement, approval=approval),
        {"recursion_limit": 30},
    )
    return out, ledger


def test_valid_live_plan_is_verified_then_refused_without_approval():
    client = FakeClient([payload(valid_plan())])
    out, ledger = run_live(client)

    assert out["phase"] == Phase.REFUSED.value
    assert ledger.count() == 0
    assert out["attempts"][0]["provider"] == "fake"
    assert out["attempts"][0]["model"] == "fake-model"
    assert out["attempts"][0]["cost_usd"] == 0.01


def test_approved_live_plan_executes_in_the_controlled_sink():
    client = FakeClient([payload(valid_plan())])
    approval = approval_for(
        "RUN-LIVE", canonical_plan_digest(valid_plan()), SPEC.digest
    )
    out, ledger = run_live(client, approval=approval)

    assert out["phase"] == Phase.DONE.value
    assert ledger.count() == 2


def test_invalid_json_is_a_controlled_failure():
    client = FakeClient(["I cannot help with that."])
    out, ledger = run_live(client, max_retries=2)

    assert out["phase"] == Phase.FAILED.value
    assert out["attempts"][-1]["error_code"] == "PLAN_PARSE_ERROR"
    assert ledger.count() == 0


def test_schema_violation_is_a_controlled_failure():
    client = FakeClient(['{"goal": "Build an expense service", "tasks": []}'])
    out, ledger = run_live(client, max_retries=2)

    assert out["phase"] == Phase.FAILED.value
    assert out["attempts"][-1]["error_code"] == "PLAN_SCHEMA_ERROR"
    assert ledger.count() == 0


def test_provider_error_terminates_without_side_effects():
    client = FakeClient(error=TimeoutError("timed out"))
    out, ledger = run_live(client, max_retries=2)

    assert out["phase"] == Phase.FAILED.value
    assert out["attempts"][-1]["error_code"] == "PROVIDER_ERROR"
    assert "TimeoutError" in out["attempts"][-1]["error_code"] + out["error"]
    assert ledger.count() == 0


def test_cycle_is_repaired_with_feedback_from_the_previous_attempt():
    client = FakeClient([payload(cycle_plan()), payload(valid_plan())])
    out, ledger = run_live(client)

    assert len(out["attempts"]) == 2
    assert out["attempts"][0]["plan_digest"] != out["attempts"][1]["plan_digest"]
    assert "CYCLE" in client.prompts[1]
    assert out["phase"] == Phase.REFUSED.value
    assert ledger.count() == 0


def test_model_cannot_change_the_frozen_goal():
    changed = valid_plan().model_copy(update={"goal": "A totally different goal"})
    client = FakeClient([payload(changed)])
    out, ledger = run_live(client, max_retries=1)

    assert out["phase"] == Phase.REJECTED.value
    assert "GOAL_CHANGED" in [item["code"] for item in out["issues"]]
    assert ledger.count() == 0


def test_prompt_is_bound_to_the_frozen_specification():
    prompt = build_repair_prompt(SPEC, 1, [])

    assert SPEC.goal.statement in prompt
    assert "R1" in prompt and "AC-SEC" in prompt
    assert "do not change the goal" in prompt
    assert f"max_budget={SPEC.max_budget}" in prompt


def test_feedback_changes_the_prompt_digest():
    first = prompt_digest(build_repair_prompt(SPEC, 1, []))
    second = prompt_digest(
        build_repair_prompt(SPEC, 2, [{"code": "CYCLE", "message": "cycle"}])
    )

    assert first != second


def test_live_planner_holds_no_control_plane_authority():
    client = FakeClient([])
    planner = LivePlanner(client)

    assert set(vars(planner)) == {"client", "model", "instruction"}
    assert not hasattr(planner, "ledger")
    assert not hasattr(planner, "authorize")


def test_deterministic_and_live_planners_are_swappable():
    deterministic = ControlPlane(
        SPEC, lambda spec, attempt: valid_plan(), EffectLedger()
    )
    live = ControlPlane(
        SPEC, LivePlanner(FakeClient([payload(valid_plan())])), EffectLedger()
    )

    state = initial_state("RUN-X", SPEC.digest, SPEC.goal.statement)

    assert (
        deterministic.build().invoke(state, {"recursion_limit": 30})["phase"]
        == (live.build().invoke(state, {"recursion_limit": 30})["phase"])
    )


@pytest.mark.parametrize("code", ["PROVIDER_ERROR", "PLAN_PARSE_ERROR"])
def test_failure_attempts_are_recorded_without_plans(code):
    client = (
        FakeClient(error=RuntimeError("boom"))
        if code == "PROVIDER_ERROR"
        else FakeClient(["no json"])
    )

    out, _ = run_live(client, max_retries=1)

    assert out["attempts"][-1]["plan_digest"] is None
    assert out["attempts"][-1]["error_code"] == code
