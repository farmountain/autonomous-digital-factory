"""Governed self-improvement: champion/challenger, shadow, canary, rollback (W12-D6).

A challenger is promoted only if it improves the objective without violating any
hard constraint. Shadow mode has no production effect. Canary requires an
approval and rolls back automatically on a gate regression.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Decision(StrEnum):
    KEEP_CHAMPION = "KEEP_CHAMPION"
    SHADOW = "SHADOW"
    REJECT = "REJECT"


@dataclass(frozen=True)
class PolicyVersion:
    policy_id: str
    version: str
    parent_version: str
    objective: str
    constraints: tuple[str, ...]
    evaluation_ref: str
    rollback_to: str

    def __post_init__(self) -> None:
        if not all(
            (
                self.policy_id,
                self.version,
                self.objective,
                self.evaluation_ref,
                self.rollback_to,
            )
        ):
            raise ValueError("policy version is missing a required field")
        if not self.constraints:
            raise ValueError("policy must declare hard constraints")


@dataclass(frozen=True)
class ChallengerMetrics:
    verified_cost: float
    on_time_rate: float
    dispute_rate: float
    evidence_completeness: float
    authorization_violations: int
    sample_size: int


def evaluate(
    challenger: ChallengerMetrics, champion: ChallengerMetrics
) -> tuple[Decision, tuple[str, ...]]:
    reasons: list[str] = []
    if challenger.authorization_violations or challenger.evidence_completeness < 1.0:
        return Decision.REJECT, ("hard constraint violated",)
    if challenger.dispute_rate > champion.dispute_rate:
        reasons.append("dispute rate regressed")
    improved = (
        challenger.verified_cost < champion.verified_cost
        and challenger.on_time_rate >= champion.on_time_rate
    )
    if not improved:
        return Decision.KEEP_CHAMPION, ("no improvement on the objective",)
    if challenger.dispute_rate > champion.dispute_rate:
        return Decision.KEEP_CHAMPION, tuple(reasons)
    if challenger.sample_size < 30:
        return Decision.KEEP_CHAMPION, ("sample below minimum; no promotion",)
    return Decision.SHADOW, ()


class RolloutState(StrEnum):
    SHADOW = "SHADOW"
    CANARY = "CANARY"
    PROMOTED = "PROMOTED"
    ROLLED_BACK = "ROLLED_BACK"


@dataclass
class Rollout:
    state: RolloutState = RolloutState.SHADOW
    canary_percent: float = 0.0
    history: list[str] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.history is None:
            self.history = []

    def start_canary(self, *, percent: float, approval_ref: str) -> None:
        if not approval_ref:
            raise PermissionError("canary requires an approval reference")
        if not 0.0 < percent <= 10.0:
            raise ValueError("canary percentage must be within 0..10")
        if self.state is not RolloutState.SHADOW:
            raise ValueError("canary can only start from shadow")
        self.canary_percent = percent
        self.state = RolloutState.CANARY
        self.history.append("CANARY")

    def monitor(self, *, gate_regressed: bool) -> None:
        if self.state is RolloutState.CANARY and gate_regressed:
            self.state = RolloutState.ROLLED_BACK
            self.canary_percent = 0.0
            self.history.append("ROLLED_BACK")

    def promote(self) -> None:
        if self.state is not RolloutState.CANARY:
            raise PermissionError("promotion requires a healthy canary")
        self.state = RolloutState.PROMOTED
        self.history.append("PROMOTED")
