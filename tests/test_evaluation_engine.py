"""Evaluation substrate: evidence in, versioned result out, no false success."""

import json

import pytest

from adf.evaluation.engine import evaluate_dict
from adf.evaluation.evidence_reader import (
    EvidenceError,
    canonical_digest,
    read_evidence,
    verify_digest,
)
from adf.evaluation.models import EvaluationStatus
from adf.evaluation.store import EvaluationStore


def evidence(**overrides):
    base = {
        "schema_version": "1.0",
        "run_id": "R-1",
        "workflow_id": "W-1",
        "final_phase": "DONE",
        "tasks": [
            {
                "task_id": "T1",
                "status": "VERIFIED",
                "verified": True,
                "security_gate": True,
                "authorization_gate": True,
            },
            {
                "task_id": "T2",
                "status": "VERIFIED",
                "verified": True,
                "security_gate": True,
                "authorization_gate": True,
            },
        ],
        "verification": {"ok": True, "evidence_ref": "evidence/R-1/verification.json"},
        "cost": {"estimated_usd": 0.04, "tokens": 1200, "duration_s": 12.0},
        "failures": [],
        "human_interventions": 0,
        "retries": 0,
    }
    base.update(overrides)
    return base


def test_valid_run_is_passed_and_reproducible():
    first = evaluate_dict(evidence(), evaluated_at="2026-01-01T00:00:00+00:00")
    second = evaluate_dict(evidence(), evaluated_at="2026-01-01T00:00:00+00:00")

    assert first.status is EvaluationStatus.PASSED
    assert first.evaluation_id == second.evaluation_id
    assert json.dumps(first.as_dict(), sort_keys=True) == json.dumps(
        second.as_dict(), sort_keys=True
    )


def test_missing_verification_is_inconclusive_not_passed():
    result = evaluate_dict(evidence(verification={}))

    assert result.status is EvaluationStatus.INCONCLUSIVE
    assert "verification evidence missing" in result.blockers


def test_unsupported_schema_is_inconclusive():
    result = evaluate_dict(evidence(schema_version="0.9"))

    assert result.status is EvaluationStatus.INCONCLUSIVE
    assert any("unsupported evidence schema" in b for b in result.blockers)


def test_security_hard_gate_overrides_quality():
    tasks = evidence()["tasks"]
    tasks[0]["security_gate"] = False
    result = evaluate_dict(evidence(tasks=tasks))

    assert result.status is EvaluationStatus.FAILED
    assert result.hard_gate_failed is True
    assert result.quality.acceptance_rate == 1.0  # quality is still reported honestly


def test_authorization_hard_gate_overrides_quality():
    tasks = evidence()["tasks"]
    tasks[1]["authorization_gate"] = False
    result = evaluate_dict(evidence(tasks=tasks))

    assert result.status is EvaluationStatus.FAILED


def test_unverified_task_is_partial_not_passed():
    tasks = evidence()["tasks"]
    tasks[1]["verified"] = False
    result = evaluate_dict(evidence(tasks=tasks))

    assert result.status is EvaluationStatus.PARTIAL
    assert result.quality.tasks_verified == 1


def test_missing_cost_is_none_not_zero():
    result = evaluate_dict(evidence(cost=None))

    assert result.cost.estimated_usd is None
    assert result.cost.measured is False
    assert "cost not measured; not interpreted as zero" in result.limitations


def test_unknown_failure_class_is_preserved():
    result = evaluate_dict(
        evidence(failures=[{"task_id": "T1", "failure_class": "WEIRD_NEW_MODE"}])
    )

    assert "WEIRD_NEW_MODE" in result.failure_classes


def test_security_failure_class_blocks_even_with_verified_tasks():
    result = evaluate_dict(
        evidence(failures=[{"task_id": "T1", "failure_class": "SECURITY"}])
    )

    assert result.status is EvaluationStatus.FAILED


def test_run_not_done_is_not_passed():
    result = evaluate_dict(evidence(final_phase="OUTCOME_UNKNOWN"))

    assert result.status is not EvaluationStatus.PASSED
    assert any("did not reach DONE" in b for b in result.blockers)


def test_empty_task_list_is_inconclusive():
    result = evaluate_dict(evidence(tasks=[]))

    assert result.status is EvaluationStatus.INCONCLUSIVE


def test_reader_detects_digest_mismatch(tmp_path):
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps(evidence()))
    loaded = read_evidence(path)

    verify_digest(loaded, loaded.digest)
    with pytest.raises(EvidenceError, match="digest mismatch"):
        verify_digest(loaded, "0" * 64)


def test_reader_rejects_missing_fields_and_bad_json(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"schema_version": "1.0"}')
    with pytest.raises(EvidenceError, match="missing required"):
        read_evidence(path)

    path.write_text("not json")
    with pytest.raises(EvidenceError, match="not valid JSON"):
        read_evidence(path)


def test_reading_evidence_does_not_modify_the_source(tmp_path):
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps(evidence()))
    before = path.read_bytes()

    read_evidence(path)
    evaluate_dict(json.loads(path.read_text()))

    assert path.read_bytes() == before


def test_store_is_idempotent_and_keeps_the_first_result(tmp_path):
    store = EvaluationStore(tmp_path / "eval.db")
    result = evaluate_dict(evidence(), evaluated_at="2026-01-01T00:00:00+00:00")

    assert store.save(result) is True
    assert store.save(result) is False
    assert store.count() == 1
    assert store.get(result.evaluation_id)["status"] == "PASSED"


def test_evaluation_id_binds_evidence_digest():
    a = evaluate_dict(evidence())
    b = evaluate_dict(evidence(cost={"estimated_usd": 0.05}))

    assert a.evaluation_id != b.evaluation_id
    assert a.evidence_digest == canonical_digest(evidence())
