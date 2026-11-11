"""Execution authorization (W4-V3/V4).

    ACCEPTED      plan passed independent verification
    AUTHENTICATED principal identity verified
    AUTHORIZED    principal may approve this exact intent
    EXECUTED      effects applied
    VERIFIED      effects independently checked

This module decides AUTHORIZED. It never executes and never infers permission
from an accepted plan.

Binding: run id, plan digest, specification digest, scope and policy version.
A changed plan, spec, scope or policy invalidates the approval. Expiry, decision
and revocation are checked last and fail closed.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict

from adf.control.identity import (
    ApprovalEvidence,
    ApprovalPolicy,
    AuthenticationError,
    AuthorizationError,
    LocalTestAuthenticator,
)
from adf.control.revocation import RevocationStore, RevocationUnavailable
from adf.control.state import Phase


class AuthorizationDecision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    authorized: bool
    reason: str
    plan_digest: str | None = None
    subject: str | None = None
    token: str | None = None


def authorization_token(evidence: ApprovalEvidence, principal_subject: str) -> str:
    canonical = f"{evidence.binding_payload()}|{principal_subject}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def authorize(
    phase: str,
    run_id: str,
    plan_digest: str | None,
    specification_digest: str,
    evidence: dict | None,
    authenticator: LocalTestAuthenticator | None,
    policy: ApprovalPolicy | None,
    revocation: RevocationStore | None,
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

    if authenticator is None or policy is None or revocation is None:
        return AuthorizationDecision(
            authorized=False,
            reason="Authorization is not configured: authenticator, policy and "
            "revocation are all required.",
            plan_digest=plan_digest,
        )

    if evidence is None:
        return AuthorizationDecision(
            authorized=False,
            reason="ACCEPTED does not authorize execution: no approval evidence.",
            plan_digest=plan_digest,
        )

    try:
        record = ApprovalEvidence(**evidence)
    except ValueError as error:
        return AuthorizationDecision(
            authorized=False,
            reason=f"Approval evidence is malformed: {error}",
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

    if record.specification_digest != specification_digest:
        return AuthorizationDecision(
            authorized=False,
            reason="Approval does not match the frozen specification.",
            plan_digest=plan_digest,
        )

    try:
        principal = authenticator.authenticate(record)
    except AuthenticationError as error:
        return AuthorizationDecision(
            authorized=False,
            reason=f"Authentication failed: {error}",
            plan_digest=plan_digest,
        )

    try:
        policy.evaluate(principal, record)
    except AuthorizationError as error:
        return AuthorizationDecision(
            authorized=False,
            reason=f"Authorization denied: {error}",
            plan_digest=plan_digest,
            subject=principal.subject,
        )

    if record.decision != "APPROVED":
        return AuthorizationDecision(
            authorized=False,
            reason=f"Approval decision is {record.decision!r}, not APPROVED.",
            plan_digest=plan_digest,
            subject=principal.subject,
        )

    if not record.is_valid_at(moment):
        return AuthorizationDecision(
            authorized=False,
            reason="Approval has expired.",
            plan_digest=plan_digest,
            subject=principal.subject,
        )

    try:
        revoked = revocation.is_revoked(record.approval_id)
    except RevocationUnavailable as error:
        return AuthorizationDecision(
            authorized=False,
            reason=f"Revocation check unavailable, failing closed: {error}",
            plan_digest=plan_digest,
            subject=principal.subject,
        )

    if revoked:
        return AuthorizationDecision(
            authorized=False,
            reason="Approval has been revoked.",
            plan_digest=plan_digest,
            subject=principal.subject,
        )

    return AuthorizationDecision(
        authorized=True,
        reason=f"Approved by {principal.subject} ({principal.issuer}).",
        plan_digest=plan_digest,
        subject=principal.subject,
        token=authorization_token(record, principal.subject),
    )
