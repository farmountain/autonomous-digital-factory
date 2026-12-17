"""GoalContract — frozen output of UGQM Minimal Engine (UGC v0.1 aligned)."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
from dataclasses import dataclass, field
from enum import StrEnum


class QualificationStatus(StrEnum):
    QUALIFIED = "QUALIFIED"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True)
class AcceptanceCriterion:
    id: str
    description: str
    measurement: str
    mandatory: bool = True

    def __post_init__(self) -> None:
        if not self.id or not self.description or not self.measurement:
            raise ValueError("criterion requires id, description and measurement")


@dataclass(frozen=True)
class GoalContract:
    goal_contract_id: str
    version: str
    intent: str
    boundaries: tuple[str, ...]
    acceptance_criteria: tuple[AcceptanceCriterion, ...]
    authorization_scope: tuple[str, ...]
    economic_budget: float
    frozen_at: str
    sha256: str

    def __post_init__(self) -> None:
        if not self.goal_contract_id or not self.intent:
            raise ValueError("goal_contract_id and intent are required")
        if not self.acceptance_criteria:
            raise ValueError("at least one acceptance criterion is required")
        if not all(c.mandatory for c in self.acceptance_criteria):
            raise ValueError("all criteria in a frozen contract must be mandatory")
        if (
            isinstance(self.economic_budget, bool)
            or not isinstance(self.economic_budget, (int, float))
            or not math.isfinite(self.economic_budget)
            or self.economic_budget < 0
        ):
            raise ValueError("economic_budget must be finite and non-negative")

    @staticmethod
    def compute_sha(
        goal_contract_id: str,
        version: str,
        intent: str,
        boundaries: tuple[str, ...],
        criteria: tuple[AcceptanceCriterion, ...],
        authorization_scope: tuple[str, ...],
        economic_budget: float,
        frozen_at: str,
    ) -> str:
        material = json.dumps(
            {
                "goal_contract_id": goal_contract_id,
                "version": version,
                "intent": intent,
                "boundaries": list(boundaries),
                "criteria": [
                    {
                        "id": c.id,
                        "description": c.description,
                        "measurement": c.measurement,
                    }
                    for c in criteria
                ],
                "authorization_scope": list(authorization_scope),
                "economic_budget": economic_budget,
                "frozen_at": frozen_at,
            },
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def verify_sha(self) -> bool:
        """Recompute the frozen contract digest instead of trusting its stored claim."""
        if not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            return False
        try:
            actual = self.compute_sha(
                goal_contract_id=self.goal_contract_id,
                version=self.version,
                intent=self.intent,
                boundaries=self.boundaries,
                criteria=self.acceptance_criteria,
                authorization_scope=self.authorization_scope,
                economic_budget=self.economic_budget,
                frozen_at=self.frozen_at,
            )
        except (TypeError, ValueError):
            return False
        return hmac.compare_digest(actual, self.sha256)


@dataclass(frozen=True)
class QualificationResult:
    status: QualificationStatus
    contract: GoalContract | None
    reasons: tuple[str, ...] = field(default_factory=tuple)

    @property
    def qualified(self) -> bool:
        is_qualified = self.status is QualificationStatus.QUALIFIED
        return is_qualified and self.contract is not None
