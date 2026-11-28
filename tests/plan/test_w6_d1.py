"""W6-D1 — evaluation contract: dataset+evaluator binding, hard-gate precedence."""

from __future__ import annotations

from adf.evaluation.engine import evaluate_dict, evaluation_contract_id
from adf.evaluation.models import EvaluationStatus


def payload(**overrides) -> dict:
    base = {
        "schema_version": "1.0",
        "run_id": "run-1",
        "workflow_id": "wf-1",
        "final_phase": "DONE",
        "tasks": [
            {
                "task_id": "t1",
                "verified": True,
                "security_gate": True,
                "authorization_gate": True,
            }
        ],
        "verification": {"ok": True},
        "cost": {"estimated_usd": 1.0},
        "benchmark": {"dataset_id": "adf-50", "dataset_version": "1.0.0"},
    }
    base.update(overrides)
    return base


def test_contract_records_dataset_and_evaluator_versions():
    result = evaluate_dict(payload())
    assert result.status is EvaluationStatus.PASSED
    assert result.dataset_id == "adf-50"
    assert result.dataset_version == "1.0.0"
    assert result.evaluator_version == "adf-eval-0.1.0"
    assert len(result.contract_id) == 32
    assert result.as_dict()["contract_id"] == result.contract_id


def test_contract_id_is_stable_and_version_sensitive():
    a = evaluation_contract_id(
        schema_version="1.0",
        evaluator_version="adf-eval-0.1.0",
        dataset_id="adf-50",
        dataset_version="1.0.0",
    )
    b = evaluation_contract_id(
        schema_version="1.0",
        evaluator_version="adf-eval-0.1.0",
        dataset_id="adf-50",
        dataset_version="1.0.0",
    )
    c = evaluation_contract_id(
        schema_version="1.0",
        evaluator_version="adf-eval-0.1.0",
        dataset_id="adf-50",
        dataset_version="1.1.0",
    )
    assert a == b != c


def test_negative_missing_dataset_version_cannot_be_conclusive():
    evidence = payload(benchmark={"dataset_id": "adf-50"})
    result = evaluate_dict(evidence)
    assert result.status is EvaluationStatus.INCONCLUSIVE
    assert any("dataset id and version" in b for b in result.blockers)


def test_negative_hard_gate_failure_overrides_perfect_quality():
    evidence = payload(
        tasks=[
            {
                "task_id": "t1",
                "verified": True,
                "security_gate": False,
                "authorization_gate": True,
            }
        ]
    )
    result = evaluate_dict(evidence)
    assert result.quality.acceptance_rate == 1.0
    assert result.status is EvaluationStatus.FAILED
    assert result.hard_gate_failed is True


def test_negative_unsupported_schema_is_inconclusive():
    result = evaluate_dict(payload(schema_version="9.9"))
    assert result.status is EvaluationStatus.INCONCLUSIVE
    assert any("unsupported evidence schema" in b for b in result.blockers)
