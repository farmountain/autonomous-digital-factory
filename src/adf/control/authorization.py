"""Execution authorization (Week 4 W4.3, AC-05/06/07/08).

ACCEPTED is a judgement about a plan. AUTHORIZED is a judgement about whether
this run may act on it. They are different questions with different evidence:

    accepted plan  +  matching, unexpired human approval  ->  authorized
    accepted plan  +  no approval                          ->  refused
    rejected plan  +  any approval                         ->  refused

Nothing here executes anything. It returns a decision, and the decision is
bound to the plan digest so it cannot be replayed onto a different plan.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict

from adf.control.state import Approval, Phase


class AuthorizationDecision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    authorized: bool
    reason: str
    plan_digest: str | None = None
    token: str | None = None


def authorization_token(approval: Approval, run_id: str) -> str:
    canonical = (
        f"{approval.approval_id}|{run_id}|{approval.plan_digest}|{approval.approver}"
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def authorize(
    phase: str,
    run_id: str,
    plan_digest: str | None,
    approval: dict | None,
    now: datetime | None = None,
) -> AuthorizationDecision:
    moment = now or datetime.now(UTC)

    if phase not in {Phase.VERIFIED.value, Phase.AWAITING_AUTHORIZATION.value}:
        return AuthorizationDecision(
            authorized=False,
            reason=f"Plan is not in a verified state (phase={phase}).",
            plan_digest=plan_digest,
        )

    if plan_digest is None:
        return AuthorizationDecision(
            authorized=False, reason="No verified plan to authorize."
        )

    if approval is None:
        return AuthorizationDecision(
            authorized=False,
            reason="ACCEPTED does not authorize execution: no human approval.",
            plan_digest=plan_digest,
        )

    try:
        record = Approval(**approval)
    except ValueError as error:
        return AuthorizationDecision(
            authorized=False,
            reason=f"Approval record is invalid: {error}",
            plan_digest=plan_digest,
        )

    if record.run_id != run_id:
        return AuthorizationDecision(
            authorized=False,
            reason="Approval belongs to a different run.",
            plan_digest=plan_digest,
        )

    if record.plan_digest != plan_digest:
        return AuthorizationDecision(
            authorized=False,
            reason="Approval does not match the verified plan.",
            plan_digest=plan_digest,
        )

    if not record.approver.strip():
        return AuthorizationDecision(
            authorized=False,
            reason="Approval has no approver.",
            plan_digest=plan_digest,
        )

    if not record.is_valid_at(moment):
        return AuthorizationDecision(
            authorized=False, reason="Approval has expired.", plan_digest=plan_digest
        )

    return AuthorizationDecision(
        authorized=True,
        reason=f"Approved by {record.approver}.",
        plan_digest=plan_digest,
        token=authorization_token(record, run_id),
    )
