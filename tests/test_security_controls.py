"""Threat model, sandbox invariants and evidence signing (Week 5 Day 3)."""

import pytest

from adf.security.evidence_signing import SignatureError, Signer
from adf.security.sandbox_policy import SandboxSpec
from adf.security.threat_model import Stride, Threat, ThreatModel, load_threat_model


def test_repository_threat_model_is_complete_and_covers_stride():
    model = load_threat_model("config/security/threat_model.yaml")
    report = model.validate()

    assert report["complete"] is True
    assert report["missing_categories"] == []
    assert report["threats"] >= 8


def test_threat_model_reports_missing_category():
    model = ThreatModel(
        (
            Threat(
                "T-1",
                "execution",
                Stride.TAMPERING,
                "x",
                "digest check",
                "tests/test_audit_chain.py::test",
            ),
        )
    )

    report = model.validate()

    assert report["complete"] is False
    assert "SPOOFING" in report["missing_categories"]


def test_threat_without_test_reference_is_incomplete():
    model = ThreatModel((Threat("T-2", "p", Stride.SPOOFING, "s", "c", ""),))

    assert model.validate()["uncovered_threats"] == ["T-2"]


def test_incomplete_threat_entry_is_rejected():
    with pytest.raises(ValueError, match="incomplete"):
        Threat("", "p", Stride.SPOOFING, "s", "c", "t")


def test_threats_counted_per_plane():
    model = load_threat_model("config/security/threat_model.yaml")

    assert model.by_plane()["execution"] >= 2


def test_safe_sandbox_has_no_violations():
    assert SandboxSpec().violations() == []
    SandboxSpec().assert_safe()


@pytest.mark.parametrize(
    "overrides",
    [
        {"read_only_root": False},
        {"network": "bridge"},
        {"drop_all_capabilities": False},
        {"no_new_privileges": False},
        {"run_as_non_root": False},
        {"tmpfs_only_writes": False},
    ],
)
def test_each_weakening_is_reported(overrides):
    spec = SandboxSpec(**overrides)

    assert spec.violations()
    with pytest.raises(ValueError, match="unsafe sandbox"):
        spec.assert_safe()


def test_signature_detects_tampering():
    signer = Signer(b"0123456789abcdef")
    signature = signer.sign(b"evidence")

    signer.verify(b"evidence", signature)

    with pytest.raises(SignatureError):
        signer.verify(b"tampered", signature)


def test_short_signing_key_is_rejected():
    with pytest.raises(ValueError):
        Signer(b"short")


def test_threat_model_config_rejects_missing_test(tmp_path):
    config = tmp_path / "threats.yaml"
    config.write_text(
        "threats:\n"
        "  - id: T-9\n"
        "    plane: p\n"
        "    category: SPOOFING\n"
        "    scenario: s\n"
        "    control: c\n"
        "    test: ''\n"
    )

    with pytest.raises(ValueError):
        load_threat_model(config)
