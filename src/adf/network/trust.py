"""Identity credentials and multi-dimensional trust (W11-D3).

Credentials are verified against trusted issuers, expiry and revocation. Trust
is multi-dimensional with an explicit sample size; it is not collapsed into a
single star rating, and identity does not imply capability quality.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Credential:
    credential_id: str
    issuer: str
    subject_org: str
    kind: str
    scope: str
    issued_at: float
    expires_at: float
    signature_valid: bool
    revoked: bool = False


def verify_credential(
    credential: Credential, *, trusted_issuers: frozenset[str], now: float
) -> tuple[str, ...]:
    reasons: list[str] = []
    if credential.issuer not in trusted_issuers:
        reasons.append("issuer is not trusted")
    if not credential.signature_valid:
        reasons.append("credential signature is not verified")
    if credential.revoked:
        reasons.append("credential is revoked")
    if credential.expires_at <= now:
        reasons.append("credential has expired")
    if not credential.scope:
        reasons.append("credential has no scope")
    return tuple(reasons)


@dataclass(frozen=True)
class TrustAssessment:
    identity: float
    capability: float
    security: float
    performance: float
    evidence_quality: float
    sample_size: int

    def __post_init__(self) -> None:
        for name in (
            "identity",
            "capability",
            "security",
            "performance",
            "evidence_quality",
        ):
            value = getattr(self, name)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be within 0..1")
        if self.sample_size < 0:
            raise ValueError("sample size cannot be negative")

    @property
    def confidence(self) -> str:
        if self.sample_size < 10:
            return "LOW"
        if self.sample_size < 100:
            return "MEDIUM"
        return "HIGH"

    def as_dict(self) -> dict:
        return {
            "identity": self.identity,
            "capability": self.capability,
            "security": self.security,
            "performance": self.performance,
            "evidence_quality": self.evidence_quality,
            "sample_size": self.sample_size,
            "confidence": self.confidence,
        }


def assess(
    *,
    identity_verified: bool,
    capability_verified: bool,
    security_findings: int,
    sla_successes: int,
    sla_trials: int,
    evidence_complete: bool,
) -> TrustAssessment:
    if sla_trials < 0 or sla_successes < 0 or sla_successes > sla_trials:
        raise ValueError("invalid SLA observations")
    if sla_trials == 0:
        performance = 0.0
    else:
        performance = sla_successes / sla_trials
    return TrustAssessment(
        identity=1.0 if identity_verified else 0.0,
        capability=1.0 if capability_verified else 0.0,
        security=max(0.0, 1.0 - 0.25 * security_findings),
        performance=performance,
        evidence_quality=1.0 if evidence_complete else 0.0,
        sample_size=sla_trials,
    )
