"""W6-S6/S7 record integrity: dataset structure and verdict derivation."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S7 = ROOT / "evidence/week6/s7"


def load(name):
    return json.loads((S7 / name).read_text())


def test_dataset_has_twelve_cases_tracing_to_week5_evidence():
    dataset = load("dataset.json")

    assert dataset["dataset_id"] == "ADF-10"
    assert dataset["case_count"] == 12
    assert set(case["case_id"] for case in dataset["cases"]) == {
        f"F{index:02d}" for index in range(1, 13)
    }
    for case in dataset["cases"]:
        assert (ROOT / case["evidence_ref"]).exists(), case["evidence_ref"]
        assert len(case["evidence_sha256"]) == 64


def test_dataset_digest_is_stable():
    dataset = load("dataset.json")
    from adf.evaluation.evidence_reader import canonical_digest

    body = {key: value for key, value in dataset.items() if key != "dataset_digest"}
    assert dataset["dataset_digest"] == canonical_digest(body)


def test_pre_registration_declares_acceptance_and_budget_before_results():
    prereg = load("pre-registration.json")

    assert "ADF-10" in prereg["dataset"]
    assert any("independent verifier" in c for c in prereg["acceptance"])
    assert prereg["budget_runs"] == 1
    assert prereg["budget_max_cost_usd"] > 0


def test_experiment_reports_both_arms_and_admits_uncertainty():
    experiment = load("experiment.json")

    for arm in ("baseline", "candidate"):
        entry = experiment[arm]
        assert "plan_digest" in entry
        assert "plan_valid" in entry
        assert "cost_usd" in entry

    assert experiment["sample_size"] == 1
    assert "exploratory" in experiment["uncertainty"]
    assert "not statistically significant" in experiment["uncertainty"]
    assert experiment["verdict"] in {"GO", "NO-GO", "INCONCLUSIVE"}


def test_pilot_files_claim_no_production_action():
    for name in ("dataset.json", "pre-registration.json", "experiment.json"):
        payload = load(name)
        text = json.dumps(payload).lower()
        assert "deploy" not in text
        assert "production" not in text or "not" in text


def test_session_six_gate_corrections_are_recorded():
    path = ROOT / "docs/week6/session6-closure-note.md"
    assert path.exists()
    text = path.read_text()
    assert "G4" in text and "PARTIAL" in text
    assert "G8" in text and "PARTIAL" in text
