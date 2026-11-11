"""The three-attempt provenance baseline is a fixed regression fixture."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import provenance_fixture  # noqa: E402


@pytest.fixture(scope="module")
def provenance(tmp_path_factory) -> dict:
    output = tmp_path_factory.mktemp("provenance")
    return provenance_fixture.run_attempts("ADF-W3-001", output)


def test_three_attempts_are_recorded(provenance):
    assert [a["attempt"] for a in provenance["attempts"]] == [1, 2, 3]


def test_execution_and_evidence_ids_are_distinct(provenance):
    assert provenance["execution_ids_distinct"] is True
    assert provenance["evidence_ids_distinct"] is True


def test_outcome_sequence_is_pass_fail_pass(provenance):
    rows = provenance["attempts"]

    assert [row["evidence_status"] for row in rows] == ["PASSED", "FAILED", "PASSED"]
    assert [row["exit_code"] for row in rows] == [0, 2, 0]
    assert rows[0]["final_status"] == "ACCEPTED"
    assert rows[1]["final_status"] == "REPLANNING"
    assert rows[2]["final_status"] == "ACCEPTED"


def test_failure_is_classified_not_retried_blindly(provenance):
    failure = provenance["attempts"][1]

    assert "classified" in failure["action"]
    assert "retryable=False" in failure["action"]


def test_provenance_separates_subject_harness_and_policy(provenance):
    assert provenance["subject_commit"]
    assert provenance["harness_commit"]
    assert len(provenance["policy_digest"]) == 64
    assert "evidence_commit" in provenance


def test_history_is_kept_on_disk(tmp_path):
    output = tmp_path / "evidence"

    provenance_fixture.run_attempts("ADF-W3-001", output)

    assert (output / "provenance.json").exists()
    executions = list((output / "executions").glob("*.json"))

    assert len(executions) == 3
    assert len(list(output.glob("*.json"))) == 4  # 3 evidence records + provenance
