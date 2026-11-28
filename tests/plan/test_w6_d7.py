"""W6-D7 — capstone harness: pre-registration, determinism, honest labels."""

from __future__ import annotations

import json

import pytest

from adf.evaluation.benchmark import build_adf50
from adf.evaluation.capstone import (
    CAPSTONE_ARMS,
    PreRegistration,
    freeze,
    load_and_verify,
    run_capstone,
)


def prereg(dataset_digest: str | None = None) -> PreRegistration:
    dataset = build_adf50()
    return PreRegistration(
        experiment_id="exp",
        dataset_id=dataset.dataset_id,
        dataset_version=dataset.version,
        dataset_digest=dataset_digest or dataset.digest(),
        arms=tuple(arm.value for arm in CAPSTONE_ARMS),
        sample_size=len(dataset.tasks),
        metric="acceptance",
        seed=7,
    )


def test_freeze_then_verify_round_trip(tmp_path):
    path = tmp_path / "pre-registration.json"
    frozen = freeze(prereg(), path)
    verified = load_and_verify(path)
    assert verified["digest"] == frozen["digest"]
    assert verified["sample_size"] == 50


def test_run_produces_fixed_denominator_and_honest_report(tmp_path):
    path = tmp_path / "pre-registration.json"
    freeze(prereg(), path)
    summary = run_capstone(path, tmp_path)
    assert summary["evidence_class"] == "synthetic"
    assert summary["raw_outcomes"] == 100
    assert summary["expected_outcomes"] == 100
    assert all(arm["n"] == 50 for arm in summary["scorecard"]["arms"])
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "SYNTHETIC" in report
    assert "live planner execution" in report
    assert "no improvement claim" in report
    raw = json.loads((tmp_path / "raw.json").read_text(encoding="utf-8"))
    assert {row["arm"] for row in raw} == {"no_plan", "freeform_plan"}
    assert all(row["cost_usd"] is None for row in raw)


def test_rerun_is_deterministic(tmp_path):
    path = tmp_path / "pre-registration.json"
    freeze(prereg(), path)
    first = run_capstone(path, tmp_path / "a")
    second = run_capstone(path, tmp_path / "b")
    assert [a["accepted"] for a in first["scorecard"]["arms"]] == [
        a["accepted"] for a in second["scorecard"]["arms"]
    ]


def test_negative_missing_pre_registration_refuses_to_run(tmp_path):
    with pytest.raises(FileNotFoundError):
        run_capstone(tmp_path / "absent.json", tmp_path)


def test_negative_tampered_pre_registration_is_rejected(tmp_path):
    path = tmp_path / "pre-registration.json"
    frozen = freeze(prereg(), path)
    body = json.loads(path.read_text(encoding="utf-8"))
    body["sample_size"] = 1
    path.write_text(json.dumps(body), encoding="utf-8")
    assert frozen["sample_size"] == 50
    with pytest.raises(ValueError, match="digest mismatch"):
        load_and_verify(path)


def test_negative_dataset_change_after_freeze_is_rejected(tmp_path):
    path = tmp_path / "pre-registration.json"
    freeze(prereg(dataset_digest="0" * 64), path)
    with pytest.raises(ValueError, match="dataset changed"):
        run_capstone(path, tmp_path)
