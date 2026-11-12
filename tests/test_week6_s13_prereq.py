"""W6-S13 pre-execution prerequisites: enforced pre-registration, raw-vs-normalized
separation, offline reconciliation. All deterministic; no live calls."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
S13 = ROOT / "evidence/week6/s13"

from adf.evaluation.preregistration import freeze, load_and_verify  # noqa: E402
from adf.governance.raw_vs_normalized import (  # noqa: E402
    NormalizedAssessment,
    RawAssessment,
    classify,
)


def test_freezed_pre_registration_is_immutable(tmp_path):
    doc = {"n": 3, "stopping": "budget"}
    path = freeze(doc, tmp_path / "pre.json")

    assert load_and_verify(path) == doc

    # a modification must invalidate, not be silently accepted
    envelope = json.loads(path.read_text())
    envelope["document"]["n"] = 99
    path.write_text(json.dumps(envelope))
    with pytest.raises(ValueError):
        load_and_verify(path)


def test_missing_pre_registration_refuses_to_run(tmp_path):
    with pytest.raises(ValueError):
        load_and_verify(tmp_path / "nope.json")


def test_raw_vs_normalized_separation_classifies_extraction_failure():
    raw = RawAssessment(produced_text=True, text_length=1200, contains_plan_marker=True)
    normalized = NormalizedAssessment(
        extracted=False, valid_dag=False, passes_criteria=False
    )

    label = classify(raw, normalized)

    assert "INCONCLUSIVE_BY_EXTRACTION" in label
    assert "not a demonstrated planning failure" in label


def test_valid_plan_not_conflated_with_parsing():
    raw = RawAssessment(produced_text=True, text_length=800, contains_plan_marker=True)
    normalized = NormalizedAssessment(
        extracted=True, valid_dag=True, passes_criteria=True
    )

    assert normalized.is_valid_plan()
    assert classify(raw, normalized).startswith("VALID_PLAN")


def test_nonew_partisan_reconciliation_holds():
    prereq = json.loads((S13 / "prereq.json").read_text())

    assert prereq["live_calls"] == 0
    assert prereq["cost_reconciliation"]["reconciled"] is True
