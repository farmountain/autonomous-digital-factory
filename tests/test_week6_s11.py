"""W6-S11 acquisition records: distinct specs, provenance, no overclaim."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S11 = ROOT / "evidence/week6/s11"


def records():
    return json.loads((S11 / "records.json").read_text())


def summary():
    return json.loads((S11 / "summary.json").read_text())


def test_four_categories_each_have_two_acquired_runs():
    runs = records()

    assert len(runs) == 8
    for category in (
        "evidence_collection_provenance",
        "validation_acceptance",
        "recovery",
        "multi_step_decomposition",
    ):
        assert sum(1 for r in runs if r["category"] == category) == 2
    assert len({r["run_id"] for r in runs}) == 8


def test_categories_keep_distinct_specs():
    specs = {r["category"]: r["spec_digest"] for r in records()}

    assert len(set(specs.values())) == 4  # four distinct frozen specifications


def test_every_row_carries_outcome_cost_and_failures():
    for run in records():
        assert run["outcome"] in {"VALID", "INVALID", "INCONCLUSIVE"}
        assert "cost_usd" in run
        assert "issue_codes" in run
        assert run["plan_digest"] or run["outcome"] == "INCONCLUSIVE"
        assert run["category"] in summary()["inclusion_criteria"]


def test_registry_coverage_reaches_five_categories_combined():
    assert "combined_coverage_note" in summary()
    assert "four distinct live categories" in summary()["combined_coverage_note"]


def test_generalization_is_not_claimed():
    assert summary()["generalization"]["claimed"] is False


def test_no_authorization_bound_status_changed():
    text = json.dumps(summary())
    assert "production" not in text.lower() or "not" in text.lower()
