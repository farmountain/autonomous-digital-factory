"""W6-S9 integrity: reproducible formula, gate separation, honest generalization."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S9 = ROOT / "evidence/week6/s9/integrity.json"


def load():
    return json.loads(S9.read_text())


def test_s8_cost_per_accepted_reconciles_from_individual_records():
    report = load()["s8_formula_reconciliation"]
    records = json.loads((ROOT / "evidence/week6/s8/records.json").read_text())

    expected = {}
    for arm in ("baseline", "candidate"):
        runs = [r for r in records if r["arm"] == arm]
        valid = [r for r in runs if r["valid"]]
        accepted = sum(r["task_count"] for r in valid)
        total = sum(r["cost_usd"] for r in runs if r["cost_usd"] is not None)
        expected[arm] = total / accepted if accepted else None

    assert report["baseline"]["cost_per_accepted_task"] == expected["baseline"]
    assert report["candidate"]["cost_per_accepted_task"] == expected["candidate"]
    assert report["baseline"]["invalid_plans_excluded_from_accepted_tasks"] is True


def test_every_s8_run_is_classified_valid_invalid_or_inconclusive():
    for outcome in load()["run_outcomes"]:
        assert outcome["outcome"] in {"VALID", "INVALID", "INCONCLUSIVE"}


def test_absolute_adoption_gate_is_strict():
    report = load()["gate_separation"]
    assert report["absolute"]["adoption_gate"]
    assert report["absolute"]["candidate_all_valid"] is False


def test_relative_regression_is_reported_separately():
    relative = load()["gate_separation"]["relative"]

    assert "candidate_not_worse_than_baseline" in relative
    assert "separate from the absolute adoption gate" in relative["note"]


def test_generalization_is_not_demonstrated_and_reasoned():
    generalization = load()["generalization"]

    assert generalization["demonstrated"] is False
    assert generalization["categories_with_evidence"] == [
        "dependency_resolution_dag_planning"
    ]
    assert "only one task category" in generalization["reason"]


def test_integrity_run_made_no_new_live_calls():
    assert load()["no_new_live_calls"] is True


def test_no_deployment_or_adoption_claim():
    assert "deploy" not in json.dumps(load())
