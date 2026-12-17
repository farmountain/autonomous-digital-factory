"""AVP five-engine independent verification gate.

Evidence references are resolved by a verifier-owned resolver. Executor-supplied
strings and self-reported success are never accepted as evidence.
"""

from __future__ import annotations

import hashlib
import hmac
import math
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import uuid4

from adf.contracts.goal import GoalContract
from adf.contracts.receipt import (
    EngineResult,
    EngineStatus,
    EvidenceReference,
    VerificationReceipt,
)

EvidenceResolver = Callable[[EvidenceReference], bytes | None]


def _verify_evidence(
    references: list[EvidenceReference],
    resolver: EvidenceResolver | None,
    expected_kind: str,
) -> tuple[EngineStatus, tuple[str, ...], tuple[str, ...]]:
    if not references:
        return EngineStatus.UNKNOWN, (), ("no evidence references supplied",)
    if resolver is None:
        evidence_ids = tuple(
            ref.evidence_id
            for ref in references
            if isinstance(ref, EvidenceReference)
        )
        return (
            EngineStatus.UNKNOWN,
            evidence_ids,
            ("independent evidence resolver unavailable",),
        )

    verified: list[str] = []
    reasons: list[str] = []
    status = EngineStatus.PASS
    for reference in references:
        if not isinstance(reference, EvidenceReference):
            status = EngineStatus.FAIL
            reasons.append("untyped evidence reference rejected")
            continue
        if reference.kind != expected_kind:
            status = EngineStatus.FAIL
            reasons.append(f"evidence kind mismatch: {reference.evidence_id}")
            continue
        try:
            payload = resolver(reference)
        except Exception as exc:  # resolver boundary: failure is UNKNOWN, not PASS
            if status is EngineStatus.PASS:
                status = EngineStatus.UNKNOWN
            reasons.append(f"evidence resolution failed: {type(exc).__name__}")
            continue
        if not isinstance(payload, bytes):
            if status is EngineStatus.PASS:
                status = EngineStatus.UNKNOWN
            reasons.append(f"evidence unavailable: {reference.evidence_id}")
            continue
        actual = hashlib.sha256(payload).hexdigest()
        if not hmac.compare_digest(actual, reference.sha256):
            status = EngineStatus.FAIL
            reasons.append(f"evidence digest mismatch: {reference.evidence_id}")
            continue
        verified.append(f"{reference.evidence_id}:{actual}")

    if status is EngineStatus.PASS and not verified:
        status = EngineStatus.UNKNOWN
    return status, tuple(verified), tuple(reasons)


def run_avp_gate(
    *,
    contract: GoalContract,
    execution_id: str,
    code_version: str,
    recorded_actions: list[str],
    test_evidence: list[EvidenceReference],
    outcome_evidence: list[EvidenceReference],
    actual_cost: float,
    evidence_resolver: EvidenceResolver | None = None,
    contract_sha_observed: str | None = None,
) -> VerificationReceipt:
    """Run the five engines. Missing independently resolvable evidence is UNKNOWN."""
    engines: list[EngineResult] = []

    # 1. Goal integrity: recompute contract digest; never trust stored SHA alone.
    goal_reasons: list[str] = []
    if not contract.verify_sha():
        goal_reasons.append("goal contract content does not match its SHA-256")
    if contract_sha_observed != contract.sha256:
        goal_reasons.append("observed frozen contract SHA is missing or mismatched")
    if not contract.acceptance_criteria:
        goal_reasons.append("no acceptance criteria")
    engines.append(
        EngineResult(
            engine="goal",
            status=EngineStatus.FAIL if goal_reasons else EngineStatus.PASS,
            evidence=(contract.sha256,),
            reasons=tuple(goal_reasons),
        )
    )

    # 2. Authorization: scope entries are exact action identifiers, not substrings.
    auth_reasons: list[str] = []
    scope = set(contract.authorization_scope)
    if not recorded_actions:
        auth_reasons.append("no recorded actions")
    for action in recorded_actions:
        if not isinstance(action, str) or action not in scope:
            auth_reasons.append(f"action outside exact declared scope: {action!r}")
    engines.append(
        EngineResult(
            engine="authorization",
            status=EngineStatus.FAIL if auth_reasons else EngineStatus.PASS,
            evidence=tuple(
                action for action in recorded_actions if isinstance(action, str)
            ),
            reasons=tuple(auth_reasons),
        )
    )

    # 3. Execution evidence: independently resolve and hash-check test artifacts.
    test_status, test_ids, test_reasons = _verify_evidence(
        test_evidence, evidence_resolver, "test"
    )
    engines.append(
        EngineResult(
            engine="execution",
            status=test_status,
            evidence=test_ids,
            reasons=test_reasons,
        )
    )

    # 4. Outcome evidence: independently resolve and hash-check outcome artifacts.
    outcome_status, outcome_ids, outcome_reasons = _verify_evidence(
        outcome_evidence, evidence_resolver, "outcome"
    )
    engines.append(
        EngineResult(
            engine="outcome",
            status=outcome_status,
            evidence=outcome_ids,
            reasons=outcome_reasons,
        )
    )

    # 5. Economic integrity: reject non-finite, negative or over-budget values.
    econ_reasons: list[str] = []
    budget = contract.economic_budget
    if (
        isinstance(actual_cost, bool)
        or not isinstance(actual_cost, (int, float))
        or not math.isfinite(actual_cost)
        or actual_cost < 0
    ):
        econ_reasons.append("actual cost must be finite and non-negative")
    elif not math.isfinite(budget) or actual_cost > budget:
        econ_reasons.append(
            f"actual cost {actual_cost} exceeds or cannot be compared "
            f"to budget {budget}"
        )
    engines.append(
        EngineResult(
            engine="economic",
            status=EngineStatus.FAIL if econ_reasons else EngineStatus.PASS,
            evidence=(str(actual_cost),),
            reasons=tuple(econ_reasons),
        )
    )

    receipt = VerificationReceipt(
        receipt_id=str(uuid4()),
        goal_contract_id=contract.goal_contract_id,
        goal_contract_sha=contract.sha256,
        execution_id=execution_id,
        code_version=code_version,
        engines=tuple(engines),
        conjunctive_pass=False,
        issued_at=datetime.now(UTC).isoformat(),
    )
    return receipt.with_sha()
