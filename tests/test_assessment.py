"""The Week 5 assessment must be derived from committed evidence (Day 7)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSESSMENT = ROOT / "docs/production-readiness/assessment-v2.json"
CAPSTONE = ROOT / "evidence/week5/capstone"


def load_assessment():
    return json.loads(ASSESSMENT.read_text())


def test_assessment_exists_and_covers_all_twelve_faults():
    assessment = load_assessment()

    assert set(assessment["faults"]) == {f"F{index:02d}" for index in range(1, 13)}


def test_every_fault_result_has_its_own_committed_record():
    for index in range(1, 13):
        path = CAPSTONE / f"F{index:02d}.json"
        assert path.exists(), f"missing evidence for F{index:02d}"
        record = json.loads(path.read_text())
        assert record["id"] == f"F{index:02d}"
        assert record["verdict"] in {"PASS", "FAIL", "NOT TESTED"}


def test_assessment_matches_the_individual_fault_records():
    assessment = load_assessment()

    for fault_id, verdict in assessment["faults"].items():
        record = json.loads((CAPSTONE / f"{fault_id}.json").read_text())
        assert record["verdict"] == verdict


def test_production_approval_is_false_and_states_reasons():
    approval = load_assessment()["production_approval"]

    assert approval["approved_for_production"] is False
    assert len(approval["reasons"]) >= 5


def test_milestone_is_accepted_with_exceptions_while_production_approval_is_denied():
    assessment = load_assessment()

    assert all(value == "PASS" for value in assessment["faults"].values())
    assert assessment["engineering_milestone_accepted"] is True
    assert "with exceptions" in assessment["acceptance_basis"]
    assert assessment["production_approval"]["approved_for_production"] is False
    assert any(gate["status"] == "NOT TESTED" for gate in assessment["gates"].values())


def test_review_corrections_preserve_the_original_and_are_traceable():
    import hashlib

    original = ROOT / "docs/production-readiness/assessment.json"
    corrected = load_assessment()

    assert (
        corrected["supersedes"]["sha256"]
        == hashlib.sha256(original.read_bytes()).hexdigest()
    )


def test_g6_and_g11_are_not_tested_overall():
    gates = load_assessment()["gates"]

    assert gates["G6"]["status"] == "NOT TESTED"
    assert gates["G11"]["status"] == "NOT TESTED"
    assert gates["G6"]["unproven"]
    assert gates["G11"]["unproven"]


def test_g2_and_g10_are_qualified_pass():
    gates = load_assessment()["gates"]

    assert gates["G2"]["status"] == "PASS"
    assert "no OTLP exporter" in gates["G2"]["qualification"]
    assert gates["G10"]["status"] == "PASS"
    assert "no deployed release" in gates["G10"]["qualification"]


def test_fault_results_and_production_approval_are_unchanged():
    corrected = load_assessment()
    original = json.loads(
        (ROOT / "docs/production-readiness/assessment.json").read_text()
    )

    assert corrected["faults"] == original["faults"]
    assert corrected["production_approval"] == original["production_approval"]


def test_carry_forward_items_are_recorded_with_acceptance_criteria():
    items = load_assessment()["carry_forward"]

    assert len(items) == 5
    assert {item["id"] for item in items} == {f"CF-0{n}" for n in range(1, 6)}
    assert all(item["acceptance"] for item in items)
