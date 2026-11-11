"""Authorization: ACCEPTED is not AUTHORIZED (AC-05, AC-06, AC-07, AC-08)."""

from datetime import UTC, datetime, timedelta

from adf.control.authorization import authorization_token, authorize
from adf.control.state import Approval, Phase

RUN = "RUN-1"
DIGEST = "a" * 64


def approval(**overrides) -> dict:
    now = datetime.now(UTC)
    fields = {
        "approval_id": "APR-1",
        "run_id": RUN,
        "plan_digest": DIGEST,
        "approver": "ops-lead",
        "approved_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
    }
    fields.update(overrides)
    return fields


def test_verified_plan_with_matching_approval_is_authorized():
    decision = authorize(Phase.VERIFIED, RUN, DIGEST, approval())

    assert decision.authorized is True
    assert decision.token == authorization_token(Approval(**approval()), RUN)


def test_accepted_plan_without_approval_is_refused():
    decision = authorize(Phase.VERIFIED, RUN, DIGEST, None)

    assert decision.authorized is False
    assert "does not authorize execution" in decision.reason


def test_approval_for_another_plan_is_refused():
    decision = authorize(Phase.VERIFIED, RUN, DIGEST, approval(plan_digest="b" * 64))

    assert decision.authorized is False
    assert "does not match" in decision.reason


def test_approval_for_another_run_is_refused():
    decision = authorize(Phase.VERIFIED, RUN, DIGEST, approval(run_id="RUN-2"))

    assert decision.authorized is False
    assert "different run" in decision.reason


def test_expired_approval_is_refused():
    now = datetime.now(UTC)
    expired = approval(expires_at=(now - timedelta(minutes=1)).isoformat())

    decision = authorize(Phase.VERIFIED, RUN, DIGEST, expired, now=now)

    assert decision.authorized is False
    assert "expired" in decision.reason


def test_blank_approver_is_refused():
    decision = authorize(Phase.VERIFIED, RUN, DIGEST, approval(approver="   "))

    assert decision.authorized is False
    assert "no approver" in decision.reason


def test_rejected_plan_cannot_be_authorized_even_with_approval():
    decision = authorize(Phase.REJECTED, RUN, DIGEST, approval())

    assert decision.authorized is False
    assert "not in a verified state" in decision.reason


def test_malformed_approval_is_refused():
    decision = authorize(Phase.VERIFIED, RUN, DIGEST, {"approval_id": "x"})

    assert decision.authorized is False
    assert "invalid" in decision.reason


def test_missing_plan_digest_is_refused():
    decision = authorize(Phase.VERIFIED, RUN, None, approval(plan_digest=None))

    assert decision.authorized is False
    assert "No verified plan" in decision.reason


def test_token_is_stable_and_bound_to_the_run():
    approval_record = Approval(**approval())

    assert authorization_token(approval_record, RUN) == authorization_token(
        approval_record, RUN
    )
    assert authorization_token(approval_record, RUN) != authorization_token(
        approval_record, "RUN-2"
    )
