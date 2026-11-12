"""W6-S13 raw-output capture and pre-registration tests (deterministic, no live)."""

from pathlib import Path

from adf.evaluation.raw_capture import capture
from adf.evaluation.raw_store import ImmutableRawStore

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


def test_capture_and_persist_is_run_scoped_and_immutable(tmp_path):
    store = ImmutableRawStore(tmp_path)
    raw = capture(
        lambda: "PLAN task A depends B",
        "S13-x",
        "baseline",
        "spec123",
        "deepseek-flash",
        {"temperature": 0},  # noqa: E501
    )
    store.write(raw)

    assert (tmp_path / "raw" / "S13-x.raw").read_text() == "PLAN task A depends B"
    assert store.verify_artifact("S13-x") is True
    assert store.verify_chain() is True


def test_tampered_stored_raw_artifact_fails_verification(tmp_path):
    store = ImmutableRawStore(tmp_path)
    store.write(
        capture(
            lambda: "PLAN task A depends B",
            "S13-x",
            "baseline",
            "spec123",
            "deepseek-flash",
            {"temperature": 0},
        )
    )  # noqa: E501
    (tmp_path / "raw" / "S13-x.raw").write_text("tampered output")

    assert store.verify_artifact("S13-x") is False
    assert store.verify_chain() is False


def test_missing_stored_pa_raises_false(tmp_path):
    store = ImmutableRawStore(tmp_path)

    assert store.verify_artifact("deadbeef") is False


def test_frozen_pre_registration_digest_is_committed():
    env = S13 / "pre-registration.json"

    assert env.exists()
    text = env.read_text()
    assert '"digest_sha256"' in text
    assert '"S13-G2"' in text  # raw-output capture gate present
