"""W11-D3 — credentials and multi-dimensional trust."""

from __future__ import annotations

import pytest

from adf.network.trust import Credential, assess, verify_credential

TRUSTED = frozenset({"https://registry.example"})


def credential(**overrides) -> Credential:
    base = dict(
        credential_id="vc-1",
        issuer="https://registry.example",
        subject_org="provider-a",
        kind="BUSINESS_IDENTITY",
        scope="logistics",
        issued_at=0.0,
        expires_at=1000.0,
        signature_valid=True,
    )
    base.update(overrides)
    return Credential(**base)


def test_valid_credential_has_no_reasons():
    assert verify_credential(credential(), trusted_issuers=TRUSTED, now=500.0) == ()


def test_trust_is_multi_dimensional_with_confidence():
    trust = assess(
        identity_verified=True,
        capability_verified=True,
        security_findings=0,
        sla_successes=90,
        sla_trials=100,
        evidence_complete=True,
    )
    assert trust.performance == 0.9
    assert trust.sample_size == 100
    assert trust.confidence == "HIGH"
    assert "overall" not in trust.as_dict()


def test_negative_expired_revoked_untrusted_and_unverified_are_rejected():
    cases = [
        credential(expires_at=100.0),
        credential(revoked=True),
        credential(issuer="https://evil.example"),
        credential(signature_valid=False),
    ]
    expected = ["expired", "revoked", "not trusted", "signature"]
    for item, word in zip(cases, expected, strict=False):
        assert any(
            word in reason
            for reason in verify_credential(item, trusted_issuers=TRUSTED, now=500.0)
        )


def test_negative_zero_sample_is_low_confidence_and_not_success():
    trust = assess(
        identity_verified=True,
        capability_verified=True,
        security_findings=0,
        sla_successes=0,
        sla_trials=0,
        evidence_complete=False,
    )
    assert trust.performance == 0.0
    assert trust.confidence == "LOW"
    assert trust.evidence_quality == 0.0


def test_negative_invalid_observations_are_rejected():
    with pytest.raises(ValueError, match="invalid SLA"):
        assess(
            identity_verified=True,
            capability_verified=True,
            security_findings=0,
            sla_successes=2,
            sla_trials=1,
            evidence_complete=True,
        )
