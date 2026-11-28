"""Read-only evaluation engine over completed run evidence.

Rules enforced here, each with a test:

- unsupported schema or missing verification -> INCONCLUSIVE;
- a failed security or authorization hard gate -> FAILED regardless of quality;
- unverified tasks -> PARTIAL at best;
- absent cost stays None (never zero);
- failure classes are reported as observed, unknown ones included;
- the result is deterministic for a fixed evidence digest and evaluator version.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

from adf.evaluation.evidence_reader import Evidence
from adf.evaluation.models import (
    EVALUATOR_VERSION,
    SCHEMA_VERSION,
    CostMetrics,
    EvaluationResult,
    EvaluationStatus,
    HardGate,
    QualityMetrics,
)

SUPPORTED_SCHEMAS = {SCHEMA_VERSION}
SECURITY_CLASSES = {"SECURITY", "AUTHORIZATION", "TENANT_ISOLATION", "DATA_INTEGRITY"}


def evaluation_id(
    evidence_digest: str, evaluator_version: str = EVALUATOR_VERSION
) -> str:
    material = f"{evidence_digest}|{evaluator_version}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


def _tasks(payload: dict) -> list[dict]:
    tasks = payload.get("tasks")
    return (
        [task for task in tasks if isinstance(task, dict)]
        if isinstance(tasks, list)
        else []
    )


def evaluation_contract_id(
    *,
    schema_version: str,
    evaluator_version: str,
    dataset_id: str,
    dataset_version: str,
) -> str:
    """Stable identity of the full evaluation contract (not just the evidence)."""
    material = "|".join(
        (schema_version, evaluator_version, dataset_id, dataset_version)
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


def _dataset(payload: dict) -> tuple[str, str]:
    candidate = payload.get("benchmark") or payload.get("dataset") or {}
    if not isinstance(candidate, dict):
        return "", ""
    dataset_id = str(candidate.get("dataset_id", "") or candidate.get("id", ""))
    dataset_version = str(
        candidate.get("dataset_version", "") or candidate.get("version", "")
    )
    return dataset_id, dataset_version


def evaluate(
    evidence: Evidence,
    *,
    evaluated_at: str | None = None,
) -> EvaluationResult:
    payload = evidence.payload
    run_id = str(payload.get("run_id", ""))
    workflow_id = str(payload.get("workflow_id", ""))
    timestamp = evaluated_at or datetime.now(UTC).isoformat()
    identifier = evaluation_id(evidence.digest)

    tasks = _tasks(payload)
    verification = payload.get("verification") or {}
    failures = payload.get("failures") or []
    failure_classes = tuple(
        str(item.get("failure_class", "UNKNOWN"))
        for item in failures
        if isinstance(item, dict)
    )

    total = len(tasks)
    verified = sum(1 for task in tasks if task.get("verified") is True)
    security_ok = all(task.get("security_gate", True) is not False for task in tasks)
    authorization_ok = all(
        task.get("authorization_gate", True) is not False for task in tasks
    )
    verification_ok = verification.get("ok") is True

    gates = [
        HardGate("security", security_ok, "tasks[].security_gate"),
        HardGate("authorization", authorization_ok, "tasks[].authorization_gate"),
    ]
    if verification:
        gates.append(HardGate("final_verification", verification_ok, "verification.ok"))
    gates = tuple(gates)

    quality = QualityMetrics(
        tasks_total=total,
        tasks_verified=verified,
        acceptance_rate=None if total == 0 else verified / total,
        verification_rate=None if total == 0 else verified / total,
        evidence_completeness=None if total == 0 else verified / total,
        human_interventions=int(payload.get("human_interventions", 0)),
        retries=int(payload.get("retries", 0)),
    )

    cost_payload = payload.get("cost")
    cost = (
        CostMetrics()
        if not isinstance(cost_payload, dict)
        else CostMetrics(
            estimated_usd=cost_payload.get("estimated_usd"),
            tokens=cost_payload.get("tokens"),
            duration_s=cost_payload.get("duration_s"),
            cost_per_accepted_task=(
                None
                if not cost_payload.get("estimated_usd") or verified == 0
                else float(cost_payload["estimated_usd"]) / verified
            ),
        )
    )

    blockers: list[str] = []
    limitations: list[str] = []

    schema = str(payload.get("schema_version", ""))
    dataset_id, dataset_version = _dataset(payload)
    dataset_claimed = bool(payload.get("benchmark") or payload.get("dataset"))
    contract_id = evaluation_contract_id(
        schema_version=schema or SCHEMA_VERSION,
        evaluator_version=EVALUATOR_VERSION,
        dataset_id=dataset_id,
        dataset_version=dataset_version,
    )
    if dataset_claimed and (not dataset_id or not dataset_version):
        blockers.append(
            "evaluation contract incomplete: dataset id and version are required"
        )
    if schema not in SUPPORTED_SCHEMAS:
        blockers.append(f"unsupported evidence schema: {schema or 'missing'}")
    if not verification:
        blockers.append("verification evidence missing")
    if not cost.measured:
        limitations.append("cost not measured; not interpreted as zero")
    if payload.get("final_phase") and payload["final_phase"] != "DONE":
        blockers.append(f"run did not reach DONE (phase={payload['final_phase']})")

    security_classes = [c for c in failure_classes if c in SECURITY_CLASSES]
    if security_classes:
        blockers.append(f"security-relevant failure classes: {security_classes}")

    verification_failed = bool(verification) and not verification_ok
    hard_failure = (
        not security_ok
        or not authorization_ok
        or bool(security_classes)
        or verification_failed
    )

    if hard_failure:
        status = EvaluationStatus.FAILED
    elif blockers:
        status = EvaluationStatus.INCONCLUSIVE
    elif total and verified == total:
        status = EvaluationStatus.PASSED
    elif total:
        status = EvaluationStatus.PARTIAL
    else:
        status = EvaluationStatus.INCONCLUSIVE
        blockers.append("no tasks in evidence")

    facts = {
        "schema_version": schema,
        "final_phase": payload.get("final_phase"),
        "verification_ok": verification_ok,
        "failed_runs_retained": True,
        "dataset_id": dataset_id,
        "dataset_version": dataset_version,
        "source_path": evidence.path,
    }

    return EvaluationResult(
        evaluation_id=identifier,
        run_id=run_id,
        workflow_id=workflow_id,
        status=status,
        quality=quality,
        cost=cost,
        failure_classes=failure_classes,
        hard_gates=gates,
        blockers=tuple(blockers),
        limitations=tuple(limitations),
        evaluator_version=EVALUATOR_VERSION,
        evidence_schema_version=schema or SCHEMA_VERSION,
        dataset_id=dataset_id,
        dataset_version=dataset_version,
        contract_id=contract_id,
        evidence_digest=evidence.digest,
        evaluated_at=timestamp,
        facts=facts,
    )


def evaluate_dict(payload: dict, *, evaluated_at: str = "1970-01-01T00:00:00+00:00"):
    """Evaluate an in-memory payload through the same code path."""

    from adf.evaluation.evidence_reader import Evidence, canonical_digest

    return evaluate(
        Evidence(payload=payload, digest=canonical_digest(payload), path="<memory>"),
        evaluated_at=evaluated_at,
    )


def canonical(result: EvaluationResult) -> str:
    return json.dumps(result.as_dict(), sort_keys=True)
