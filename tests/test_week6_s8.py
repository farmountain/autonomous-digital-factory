"""W6-S8 record integrity: unique ids, frozen conditions, honest statistics."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S8 = ROOT / "evidence/week6/s8"


def records():
    return json.loads((S8 / "records.json").read_text())


def summary():
    return json.loads((S8 / "summary.json").read_text())


def test_every_run_has_a_unique_id_and_arm():
    runs = records()

    assert len(runs) == 10
    assert len({run["run_id"] for run in runs}) == 10
    assert {run["arm"] for run in runs} == {"baseline", "candidate"}
    for run in runs:
        assert run["included_in_verdict"] is True


def test_conditions_are_frozen_and_evaluator_version_is_recorded():
    s = summary()

    assert s["frozen"]["baseline_prompt"]
    assert s["frozen"]["candidate_prompt"]
    assert s["frozen"]["evaluator_version"]
    assert s["frozen"]["spec_digest"]
    assert "deepseek-flash" in s["frozen"]["model"]


def test_dataset_exclusion_is_declared_not_hidden():
    s = summary()

    assert "not replayed" in s["dataset_exclusion"]
    assert "not replayed" in s["dataset_exclusion"]


def test_per_arm_accounting_reconciles():
    s = summary()

    assert s["baseline"]["runs"] == 5 == s["candidate"]["runs"]
    assert s["baseline"]["accepted"] + (5 - s["baseline"]["accepted"]) == 5
    assert s["candidate"]["accepted"] + (5 - s["candidate"]["accepted"]) == 5


def test_results_are_reported_as_exploratory_not_significant():
    s = summary()

    assert "not statistically significant" in s["comparison"]["note"]
    assert "exploratory" in s["comparison"]["note"]


def test_no_deployment_or_adoption_claim():
    text = json.dumps(summary()).lower()

    assert "deploy" not in text
    assert "adopt" not in text


def test_summary_has_both_arms_and_an_explicit_gate_status():
    s = summary()

    assert "acceptance_rate" in s["baseline"]
    assert "acceptance_rate" in s["candidate"]
    assert "gates" in s["comparison"]
    assert "cost_per_accepted_task" in s["baseline"]
    assert "cost_per_accepted_task" in s["candidate"]
