"""V6 evidence aggregation: missing or contradictory evidence must fail."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import week4_v6_capstone as capstone  # noqa: E402

VERIFICATION = ROOT / "docs/evidence/56-week4-v6-capstone.md"


def passing_scenario(**overrides):
    base = {"passed": True, "provider_effects": 0, "replay_effects": 0}
    base.update(overrides)
    return base


def passing_trace():
    return {
        "run_id": "RUN-1",
        "spec_digest": "spec",
        "plan_digest": "plan",
        "approval_id": "APR-1",
        "approval_digest": "aprdigest",
        "approval_binding": {
            "run_id": "RUN-1",
            "plan_digest": "plan",
            "specification_digest": "spec",
        },
        "tasks": [
            {
                "task_id": "T1",
                "task_transition_ids": ["T1#1", "T1#2"],
                "effect_idempotency_key": "key",
                "effect_transition_ids": [1, 2],
                "provider_outcome": "VERIFIED",
            }
        ],
        "verification_evidence_ref": str(VERIFICATION),
    }


def payload(**overrides):
    scenarios = {name: passing_scenario() for name in capstone.REQUIRED}
    for name in ("live_valid", "live_repair", "live_crash_resume"):
        scenarios[name] = passing_scenario(trace=passing_trace())
    scenarios["provider_response_lost"] = passing_scenario(provider_effects=1)
    scenarios["provider_outcome_unknown"] = passing_scenario(phase="OUTCOME_UNKNOWN")
    scenarios["expired_key_after_applied_effect"] = passing_scenario(
        state="RECONCILIATION_REQUIRED"
    )
    scenarios["mid_task_recovery_regression"] = passing_scenario(cases_passed=8)
    scenarios.update(overrides)
    return {"spec_digest": "spec", "scenarios": scenarios}


def test_all_scenarios_present_and_consistent_passes():
    assert capstone.evaluate(payload()) == []


def test_missing_scenario_fails():
    built = payload()
    del built["scenarios"]["approval_replay"]

    assert "missing scenario: approval_replay" in capstone.evaluate(built)


def test_failed_scenario_fails():
    problems = capstone.evaluate(payload(approval_refusal={"passed": False}))

    assert "scenario failed: approval_refusal" in problems


def test_refusal_that_produces_an_effect_fails():
    problems = capstone.evaluate(
        payload(approval_refusal=passing_scenario(provider_effects=1))
    )

    assert "approval refusal produced an effect" in problems


def test_expired_approval_that_produces_an_effect_fails():
    problems = capstone.evaluate(
        payload(expired_approval=passing_scenario(provider_effects=1))
    )

    assert "expired approval produced an effect" in problems


def test_replay_that_produces_an_effect_fails():
    problems = capstone.evaluate(
        payload(approval_replay=passing_scenario(replay_effects=2))
    )

    assert "approval replay produced an effect" in problems


def test_unknown_outcome_reaching_done_fails():
    problems = capstone.evaluate(
        payload(provider_outcome_unknown=passing_scenario(phase="DONE"))
    )

    assert "unknown outcome reached DONE" in problems


def test_expired_key_reported_as_clean_failure_fails():
    problems = capstone.evaluate(
        payload(expired_key_after_applied_effect=passing_scenario(state="FAILED"))
    )

    assert "expired key reported as a clean failure or success" in problems


def test_lost_response_duplicating_the_effect_fails():
    problems = capstone.evaluate(
        payload(provider_response_lost=passing_scenario(provider_effects=2))
    )

    assert "lost response duplicated or lost the effect" in problems


def test_missing_task_transitions_fail():
    trace = passing_trace()
    trace["tasks"][0]["task_transition_ids"] = []

    problems = capstone.evaluate(payload(live_valid=passing_scenario(trace=trace)))

    assert "live_valid/T1: no transitions" in problems


def test_missing_provider_evidence_fails():
    trace = passing_trace()
    trace["tasks"][0]["provider_outcome"] = None

    problems = capstone.evaluate(payload(live_valid=passing_scenario(trace=trace)))

    assert "live_valid/T1: no provider evidence" in problems


def test_approval_binding_mismatch_fails():
    trace = passing_trace()
    trace["approval_binding"]["run_id"] = "RUN-OTHER"

    problems = capstone.evaluate(payload(live_valid=passing_scenario(trace=trace)))

    assert "live_valid: approval binding mismatch" in problems


def test_missing_verification_ref_fails():
    trace = passing_trace()
    trace["verification_evidence_ref"] = ""

    problems = capstone.evaluate(payload(live_valid=passing_scenario(trace=trace)))

    assert "live_valid: no verification evidence ref" in problems


def test_missing_verification_file_fails(tmp_path):
    trace = passing_trace()
    trace["verification_evidence_ref"] = str(tmp_path / "absent.json")

    problems = capstone.evaluate(payload(live_valid=passing_scenario(trace=trace)))

    assert "live_valid: verification evidence file missing" in problems


def test_spec_digest_mismatch_fails():
    trace = passing_trace()
    trace["spec_digest"] = "other-spec"

    problems = capstone.evaluate(payload(live_valid=passing_scenario(trace=trace)))

    assert "live_valid: spec digest mismatch" in problems


def test_render_lists_every_required_scenario():
    lines = capstone.render(payload()["scenarios"])

    assert len(lines) == len(capstone.REQUIRED)
    assert all("passed=True" in line for line in lines)


def test_committed_capstone_is_internally_consistent():
    """The committed artifact must satisfy the same checks that produced it."""
    path = ROOT / "evidence/week4/v6/capstone.json"
    if not path.exists():
        pytest.skip("capstone.json not generated yet")
    data = json.loads(path.read_text())

    assert set(capstone.REQUIRED) <= set(data["scenarios"])
    assert data["overall"] is (not capstone.evaluate(data))
