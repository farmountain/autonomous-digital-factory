"""Deterministic UGQM Minimal Engine.

Implements the nine-question discipline of UGC v0.1 as pure rules.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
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

    if not isinstance(intent, str) or not intent.strip():
        reasons.append("intent is empty or invalid")
    if (
        isinstance(economic_budget, bool)
        or not isinstance(economic_budget, (int, float))
        or not math.isfinite(economic_budget)
        or economic_budget < 0
    ):
        reasons.append("economic_budget must be finite and non-negative")
    if not authorization_scope or not all(
        isinstance(item, str) and item.strip() for item in authorization_scope
    ):
        reasons.append("authorization_scope is empty or invalid")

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
        except (KeyError, TypeError, ValueError) as exc:
            reasons.append(f"invalid criterion: {exc}")

    if not criteria:
        reasons.append("no acceptance criteria supplied")
    else:
        for criterion in criteria:
            if not criterion.mandatory:
                reasons.append(
                    f"criterion {criterion.id} is not mandatory; all must be"
                )
            if not criterion.measurement.strip():
                reasons.append(f"criterion {criterion.id} has empty measurement")

    if reasons:
        return QualificationResult(
            status=QualificationStatus.FAIL,
            contract=None,
            reasons=tuple(reasons),
        )

    criteria_tuple = tuple(criteria)
    boundaries_tuple = tuple(boundaries or ())
    scope_tuple = tuple(authorization_scope)
    normalized_intent = intent.strip()

    goal_contract_id = str(uuid4())
    frozen_at = datetime.now(UTC).isoformat()
    sha = GoalContract.compute_sha(
        goal_contract_id=goal_contract_id,
        version=version,
        intent=normalized_intent,
        boundaries=boundaries_tuple,
        criteria=criteria_tuple,
        authorization_scope=scope_tuple,
        economic_budget=economic_budget,
        frozen_at=frozen_at,
    )

    contract = GoalContract(
        goal_contract_id=goal_contract_id,
        version=version,
        intent=normalized_intent,
        boundaries=boundaries_tuple,
        acceptance_criteria=criteria_tuple,
        authorization_scope=scope_tuple,
        economic_budget=economic_budget,
        frozen_at=frozen_at,
        sha256=sha,
    )

    return QualificationResult(
        status=QualificationStatus.QUALIFIED,
        contract=contract,
        reasons=(),
    )
