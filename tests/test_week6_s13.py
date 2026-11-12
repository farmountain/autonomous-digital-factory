"""W6-S13 raw-output capture and pre-registration tests (deterministic, no live)."""

from pathlib import Path

import pytest

from adf.evaluation.raw_capture import (
    capture,
    persist_and_verify,
    verify_artifact,
)

S13 = Path("evidence/week6/s13")


def _artifact():
    return capture(
        lambda: "PLAN task A depends B",
        "S13-x",
        "baseline",
        "spec123",
        "deepseek-flash",
        {"temperature": 0},  # noqa: E501
    )


def test_capture_and_persist_produces_immutable_digest(tmp_path):
    raw = _artifact()
    digest = persist_and_verify(raw, tmp_path)

    assert (tmp_path / f"{digest}.raw").read_text() == "PLAN task A depends B"
    assert verify_artifact(tmp_path, digest) is True


def test_tampered_raw_artifact_fails_verification(tmp_path):
    raw = _artifact()
    digest = persist_and_verify(raw, tmp_path)
    (tmp_path / f"{digest}.raw").write_text("tampered output")

    assert verify_artifact(tmp_path, digest) is False


def test_missing_raw_artifact_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        verify_artifact(tmp_path, "deadbeef")


def test_frozen_pre_registration_digest_is_committed():
    env = S13 / "pre-registration.json"

    assert env.exists()
    text = env.read_text()
    assert '"digest_sha256"' in text
    assert '"S13-G2"' in text  # raw-output capture gate present
