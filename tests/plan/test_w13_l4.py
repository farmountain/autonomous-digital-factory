"""W13-L4 — evidence engine: stale, missing, skipped and forged reports."""

from __future__ import annotations

from adf.cec.evidence import (
    CapabilityClaim,
    ClaimStatus,
    Evidence,
    VerificationLevel,
    digest,
    verify_claim,
)

COMMIT = "abc123"
ARTIFACT = digest("artifact")


def evidence(level: VerificationLevel, **overrides) -> Evidence:
    base = dict(
        level=level,
        passed=True,
        command=f"run L{level.value}",
        exit_code=0,
        commit_sha=COMMIT,
        artifact_hash=ARTIFACT,
        executed=True,
    )
    base.update(overrides)
    return Evidence(**base)


def claim(levels=(VerificationLevel.SYNTAX, VerificationLevel.UNIT)) -> CapabilityClaim:
    return CapabilityClaim(
        "cap-1", tuple(levels), tuple(evidence(level) for level in levels)
    )


def test_all_required_levels_verified():
    status, reasons = verify_claim(claim(), commit_sha=COMMIT, artifact_hash=ARTIFACT)
    assert status is ClaimStatus.VERIFIED
    assert reasons == ()


def test_negative_missing_level_caps_the_claim():
    item = CapabilityClaim(
        "cap-2",
        (VerificationLevel.UNIT, VerificationLevel.STAGING),
        (evidence(VerificationLevel.UNIT),),
    )
    status, reasons = verify_claim(item, commit_sha=COMMIT, artifact_hash=ARTIFACT)
    assert status is ClaimStatus.PARTIALLY_VERIFIED
    assert "missing levels" in reasons[0]


def test_negative_stale_commit_or_artifact_is_rejected():
    stale = claim()
    item = CapabilityClaim(
        "cap-3",
        stale.required_levels,
        (evidence(VerificationLevel.SYNTAX, commit_sha="old"),),
    )
    status, reasons = verify_claim(item, commit_sha=COMMIT, artifact_hash=ARTIFACT)
    assert status is ClaimStatus.STALE
    assert any("commit mismatch" in reason for reason in reasons)


def test_negative_unexecuted_or_failed_evidence_is_not_verified():
    item = CapabilityClaim(
        "cap-4",
        (VerificationLevel.UNIT,),
        (evidence(VerificationLevel.UNIT, executed=False),),
    )
    assert (
        verify_claim(item, commit_sha=COMMIT, artifact_hash=ARTIFACT)[0]
        is ClaimStatus.NOT_VERIFIED
    )
    failed = CapabilityClaim(
        "cap-5",
        (VerificationLevel.UNIT,),
        (evidence(VerificationLevel.UNIT, passed=False, exit_code=1),),
    )
    assert (
        verify_claim(failed, commit_sha=COMMIT, artifact_hash=ARTIFACT)[0]
        is ClaimStatus.NOT_VERIFIED
    )


def test_negative_no_evidence_is_not_verified():
    item = CapabilityClaim("cap-6", (VerificationLevel.SYNTAX,), ())
    assert (
        verify_claim(item, commit_sha=COMMIT, artifact_hash=ARTIFACT)[0]
        is ClaimStatus.NOT_VERIFIED
    )
