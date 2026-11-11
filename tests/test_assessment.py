"""The Week 5 assessment must be derived from committed evidence (Day 7)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSESSMENT = ROOT / "docs/production-readiness/assessment.json"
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


def test_engineering_acceptance_requires_all_faults_and_gates():
    assessment = load_assessment()

    all_faults = all(value == "PASS" for value in assessment["faults"].values())
    all_gates = all(gate["status"] == "PASS" for gate in assessment["gates"].values())

    assert assessment["engineering_milestone_accepted"] == (all_faults and all_gates)
