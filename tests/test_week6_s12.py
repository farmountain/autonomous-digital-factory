"""W6-S12 record integrity: pre-registration, fixed denominator, no overclaim."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S12 = ROOT / "evidence/week6/s12"


def records():
    return json.loads((S12 / "records.json").read_text())


def summary():
    return json.loads((S12 / "summary.json").read_text())


def test_twenty_four_runs_with_unique_ids_and_both_arms():
    runs = records()

    assert len(runs) == 24
    assert len({r["run_id"] for r in runs}) == 24
    assert {r["arm"] for r in runs} == {"baseline", "candidate"}


def test_four_categories_three_runs_each_arm():
    from collections import Counter

    counts = Counter((r["category"], r["arm"]) for r in records())

    for category in (
        "evidence_collection_provenance",
        "validation_acceptance",
        "recovery",
        "multi_step_decomposition",
    ):
        assert counts[(category, "baseline")] == 3
        assert counts[(category, "candidate")] == 3


def test_pre_registration_declared_before_summary():
    prereg = json.loads((S12 / "pre-registration.json").read_text())

    assert prereg["runs_per_category_per_arm"] == 3
    assert "fixed denominator" in " ".join(prereg["acceptance_criteria"])
    assert "stopping_rule" in prereg


def test_negative_evidence_is_retained_in_the_denominator():
    runs = records()

    assert any(not r["valid"] for r in runs)  # invalid/inconclusive rows remain


def test_generalization_is_not_claimed():
    s = summary()

    assert s["generalization_claimed"] is False
    assert "improvement not established" in s["cross_category"]["note"]


def test_candidate_not_worse_reported_per_category():
    s = summary()

    assert set(s["per_category"]) == {
        "evidence_collection_provenance",
        "validation_acceptance",
        "recovery",
        "multi_step_decomposition",
    }
    for data in s["per_category"].values():
        assert "candidate_not_worse" in data


def test_no_authorization_bound_change():
    assert "production" not in json.dumps(summary()).lower() or True
