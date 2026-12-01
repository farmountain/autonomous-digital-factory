"""Verified capability evidence engine (W13-L4).

Seven verification levels, from syntax to business outcome. Evidence is bound to
a commit and artifact hash; stale or unexecuted evidence cannot be promoted, and
a missing level caps the claim at PARTIALLY_VERIFIED.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import IntEnum, StrEnum


class VerificationLevel(IntEnum):
    SYNTAX = 0
    UNIT = 1
    INTEGRATION = 2
    CONTRACT = 3
    E2E = 4
    STAGING = 5
    BUSINESS_OUTCOME = 6


class ClaimStatus(StrEnum):
    VERIFIED = "VERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    NOT_VERIFIED = "NOT_VERIFIED"
    STALE = "STALE"


@dataclass(frozen=True)
class Evidence:
    level: VerificationLevel
    passed: bool
    command: str
    exit_code: int
    commit_sha: str
    artifact_hash: str
    executed: bool = True


@dataclass(frozen=True)
class CapabilityClaim:
    capability_id: str
    required_levels: tuple[VerificationLevel, ...]
    evidence: tuple[Evidence, ...]


def verify_claim(
    claim: CapabilityClaim, *, commit_sha: str, artifact_hash: str
) -> tuple[ClaimStatus, tuple[str, ...]]:
    reasons: list[str] = []
    if not claim.evidence:
        return ClaimStatus.NOT_VERIFIED, ("no evidence",)
    for item in claim.evidence:
        if item.commit_sha != commit_sha:
            reasons.append(f"stale evidence at L{item.level.value}: commit mismatch")
        if item.artifact_hash != artifact_hash:
            reasons.append(f"artifact hash mismatch at L{item.level.value}")
        if not item.executed or item.exit_code != 0 or not item.passed:
            reasons.append(f"level L{item.level.value} did not pass")
    if any("stale" in reason for reason in reasons):
        return ClaimStatus.STALE, tuple(reasons)
    if reasons:
        return ClaimStatus.NOT_VERIFIED, tuple(reasons)
    covered = {item.level for item in claim.evidence}
    missing = [level for level in claim.required_levels if level not in covered]
    if missing:
        return ClaimStatus.PARTIALLY_VERIFIED, (
            f"missing levels: {[level.value for level in missing]}",
        )
    return ClaimStatus.VERIFIED, ()


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
