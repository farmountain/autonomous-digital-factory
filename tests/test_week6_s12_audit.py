"""S12 audit is reproducible, non-execution, and states findings honestly."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "evidence/week6/s12/audit.json"


def load():
    return json.loads(AUDIT.read_text())


def test_audit_is_non_execution_and_covers_all_24_runs():
    audit = load()

    assert audit["non_execution"] is True
    assert audit["ledger_run_count"] == 24
    assert audit["ledger_unique_ids"] == 24


def test_paired_runs_have_no_reconciliation_problems():
    assert load()["pairing"]["problems"] == []


def test_provenance_failure_mode_is_identified_as_no_plan():
    assert load()["provenance_baseline_no_plan"] == 3
    assert "not established" in load()["root_finding"]


def test_pre_registration_integrity_is_honestly_admitted():
    integrity = load()["pre_registration_integrity"]

    assert integrity["rules_declared_in_source_before_execution"] is True
    assert integrity["artifact_committed_to_disk_before_first_live_call"] is False


def test_more_runs_are_not_recommended_before_understanding_provenance():
    assert (
        load()["decision"]["further_large_experiment_justified"]
        == "NO_until_provenance_failure_understood"
    )
