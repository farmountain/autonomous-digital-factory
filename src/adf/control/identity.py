"""Approval evidence and identity (W4-V4, workstream B).

Authentication and authorization are separate contracts:

    Authenticator  — verifies identity evidence, returns a trusted principal
    ApprovalPolicy — decides whether that principal may approve this scope

`LocalTestAuthenticator` is a deterministic test fixture. It proves the shape of
the contract, not production identity. A subject string alone is never
authenticated.
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field


class ApprovalEvidence(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    approval_id: str
    run_id: str
    plan_digest: str
    specification_digest: str
    approver_subject: str
    authentication_context: str
    approval_scope: str
    policy_version: str
    issued_at: str
    expires_at: str
    decision: str
    issuer: str
    revocation_ref: str = ""

    def is_valid_at(self, now: datetime) -> bool:
        return datetime.fromisoformat(self.expires_at) > now

    def binding_payload(self) -> str:
        """Everything the approval claims; any change invalidates the signature."""
        return "|".join(
            [
                self.approval_id,
                self.run_id,
                self.plan_digest,
                self.specification_digest,
                self.approver_subject,
                self.approval_scope,
                self.policy_version,
                self.decision,
                self.issuer,
            ]
        )


class Principal(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    subject: str
    issuer: str
    scopes: frozenset[str] = frozenset()
    authenticated_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class AuthenticationError(Exception):
    pass


class AuthorizationError(Exception):
    pass


class LocalTestAuthenticator:
    """Deterministic HMAC fixture. NOT production identity."""

    provider = "local-test-fixture"

    def __init__(
        self,
        secret: str = "adf-local-test-secret",
        trusted_subjects: tuple[str, ...] = ("ops-lead", "finance-lead"),
        issuer: str = "local-test-issuer",
    ) -> None:
        self.secret = secret
        self.trusted_subjects = set(trusted_subjects)
        self.issuer = issuer

    def context_for(self, evidence: ApprovalEvidence) -> str:
        signature = hmac.new(
            self.secret.encode("utf-8"),
            evidence.binding_payload().encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return f"{self.provider}:{signature}"

    def authenticate(self, evidence: ApprovalEvidence) -> Principal:
        if evidence.issuer != self.issuer:
            raise AuthenticationError(f"Untrusted issuer: {evidence.issuer}")

        if evidence.approver_subject not in self.trusted_subjects:
            raise AuthenticationError(f"Unknown principal: {evidence.approver_subject}")

        expected = self.context_for(evidence)

        if not hmac.compare_digest(expected, evidence.authentication_context):
            raise AuthenticationError("Approval signature does not verify")

        return Principal(
            subject=evidence.approver_subject,
            issuer=evidence.issuer,
            scopes=frozenset({evidence.approval_scope}),
        )


class ApprovalPolicy:
    """Which principals may approve which scope, under which policy version."""

    def __init__(
        self,
        grants: dict[str, set[str]] | None = None,
        required_scope: str = "execute:plan",
        policy_version: str = "policy-2026-11",
    ) -> None:
        self.grants = grants or {
            "ops-lead": {required_scope},
            "finance-lead": {required_scope},
        }
        self.required_scope = required_scope
        self.policy_version = policy_version

    def evaluate(self, principal: Principal, evidence: ApprovalEvidence) -> None:
        if evidence.policy_version != self.policy_version:
            raise AuthorizationError(f"Stale policy version: {evidence.policy_version}")

        if evidence.approval_scope != self.required_scope:
            raise AuthorizationError(
                f"Scope {evidence.approval_scope!r} is not {self.required_scope!r}"
            )

        allowed = self.grants.get(principal.subject, set())

        if self.required_scope not in allowed:
            raise AuthorizationError(
                f"Principal {principal.subject} may not approve {self.required_scope}"
            )
