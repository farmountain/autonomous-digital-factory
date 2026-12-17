"""Deterministic UGQM Minimal Engine.

Implements the nine-question discipline of UGC v0.1 as pure rules:
- Intent must be non-empty and specific.
- At least one measurable mandatory acceptance criterion.
- Authorization scope declared.
- Economic budget declared (can be 0 for free local runs).
- Boundaries listed (can be empty).

Returns QUALIFIED + frozen GoalContract only when all mandatory checks pass.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from adf.contracts.goal import (
    AcceptanceCriterion,
    GoalContract,
    QualificationResult,
    QualificationStatus,
)


def qualify_goal(
    *,
    intent: str,
    acceptance_criteria: list[dict],
    authorization_scope: list[str],
    economic_budget: float = 0.0,
    boundaries: list[str] | None = None,
    version: str = "ugc-v0.1",
) -> QualificationResult:
    """Qualify a goal into a frozen GoalContract or reject it."""
    reasons: list[str] = []

    if not intent or not intent.strip():
        reasons.append("intent is empty")
    if economic_budget < 0:
        reasons.append("economic_budget cannot be negative")
    if not authorization_scope:
        reasons.append("authorization_scope is empty")

    criteria: list[AcceptanceCriterion] = []
    for raw in acceptance_criteria:
        try:
            criteria.append(
                AcceptanceCriterion(
                    id=str(raw["id"]),
                    description=str(raw["description"]),
                    measurement=str(raw["measurement"]),
                    mandatory=bool(raw.get("mandatory", True)),
                )
            )
        except (KeyError, ValueError) as exc:
            reasons.append(f"invalid criterion: {exc}")

    if not criteria:
        reasons.append("no acceptance criteria supplied")
    else:
        for c in criteria:
            if not c.mandatory:
                reasons.append(f"criterion {c.id} is not mandatory; all must be")
            if not c.measurement.strip():
                reasons.append(f"criterion {c.id} has empty measurement")

    if reasons:
        return QualificationResult(
            status=QualificationStatus.FAIL,
            contract=None,
            reasons=tuple(reasons),
        )

    criteria_tuple = tuple(criteria)
    boundaries_tuple = tuple(boundaries or ())
    scope_tuple = tuple(authorization_scope)

    sha = GoalContract.compute_sha(
        intent=intent.strip(),
        boundaries=boundaries_tuple,
        criteria=criteria_tuple,
        authorization_scope=scope_tuple,
        economic_budget=economic_budget,
    )

    contract = GoalContract(
        goal_contract_id=str(uuid4()),
        version=version,
        intent=intent.strip(),
        boundaries=boundaries_tuple,
        acceptance_criteria=criteria_tuple,
        authorization_scope=scope_tuple,
        economic_budget=economic_budget,
        frozen_at=datetime.now(timezone.utc).isoformat(),
        sha256=sha,
    )

    return QualificationResult(
        status=QualificationStatus.QUALIFIED,
        contract=contract,
        reasons=(),
    )
