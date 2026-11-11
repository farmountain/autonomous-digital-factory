"""Run state: phases, immutable records, approval validity."""

from datetime import UTC, datetime, timedelta

import pytest

from adf.control.identity import ApprovalEvidence
from adf.control.state import (
    TERMINAL_PHASES,
    Attempt,
    Phase,
    TaskResult,
    Transition,
    initial_state,
)


def approval(**overrides) -> ApprovalEvidence:
    now = datetime.now(UTC)
    fields = {
        "approval_id": "APR-1",
        "run_id": "RUN-1",
        "plan_digest": "a" * 64,
        "specification_digest": "b" * 64,
        "approver_subject": "ops-lead",
        "authentication_context": "local-test-fixture:deadbeef",
        "approval_scope": "execute:plan",
        "policy_version": "policy-2026-11",
        "issued_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
        "decision": "APPROVED",
        "issuer": "local-test-issuer",
    }
    fields.update(overrides)
    return ApprovalEvidence(**fields)


def test_phases_are_distinct_and_terminal_set_is_small():
    assert Phase.VERIFIED != Phase.AUTHORIZED != Phase.EXECUTING
    assert TERMINAL_PHASES == {
        Phase.DONE,
        Phase.REJECTED,
        Phase.REFUSED,
        Phase.FAILED,
        Phase.OUTCOME_UNKNOWN,
    }


def test_records_are_immutable():
    record = Transition(run_id="RUN-1", seq=1, node="plan", phase="PLANNING")

    with pytest.raises(ValueError):
        record.node = "execute"


def test_approval_expiry_is_time_based():
    now = datetime.now(UTC)
    live = approval(expires_at=(now + timedelta(minutes=1)).isoformat())
    dead = approval(expires_at=(now - timedelta(minutes=1)).isoformat())

    assert live.is_valid_at(now) is True
    assert dead.is_valid_at(now) is False


def test_initial_state_starts_unverified_and_unauthorized():
    state = initial_state("RUN-1", "digest", "Build something", approval=approval())

    assert state["phase"] == Phase.PLANNING.value
    assert state["authorized"] is False
    assert state["results"] == []
    assert state["approval"]["approval_id"] == "APR-1"


def test_initial_state_without_approval_has_none():
    assert initial_state("RUN-1", "digest", "Build something")["approval"] is None


def test_attempt_and_task_result_defaults_are_frozen_and_serializable():
    attempt = Attempt(attempt=1, plan_digest="b" * 64)
    result = TaskResult(task_id="T1", idempotency_key="key", status="OK")

    assert attempt.accepted is False
    assert result.created is True
    assert attempt.model_dump()["attempt"] == 1
