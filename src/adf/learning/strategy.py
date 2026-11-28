"""Strategy learning from qualified outcomes only (W6-D5).

The bandit updates on outcomes that are independently verified AND carry
complete evidence. An agent's own "success" claim is not a reward signal.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class StrategyOutcome:
    arm: str
    accepted: bool
    verified: bool
    evidence_complete: bool
    cost_usd: float | None = None

    @property
    def qualified(self) -> bool:
        return self.verified and self.evidence_complete

    @property
    def reward(self) -> float:
        return 1.0 if self.accepted else 0.0


@dataclass
class ArmStats:
    pulls: int = 0
    reward: float = 0.0
    cost_total: float | None = None

    @property
    def mean(self) -> float:
        return self.reward / self.pulls if self.pulls else 0.0


@dataclass
class ContextualBandit:
    arms: tuple[str, ...]
    exploration: float = math.sqrt(2.0)
    _stats: dict[str, dict[str, ArmStats]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.arms:
            raise ValueError("at least one arm is required")
        if len(set(self.arms)) != len(self.arms):
            raise ValueError("arms must be unique")

    def _context(self, context: str) -> dict[str, ArmStats]:
        return self._stats.setdefault(context, {arm: ArmStats() for arm in self.arms})

    def select(self, context: str) -> str:
        stats = self._context(context)
        unpulled = sorted(arm for arm, item in stats.items() if item.pulls == 0)
        if unpulled:
            return unpulled[0]
        total = sum(item.pulls for item in stats.values())

        def score(arm: str) -> tuple[float, str]:
            item = stats[arm]
            bonus = self.exploration * math.sqrt(math.log(total) / item.pulls)
            return item.mean + bonus, arm

        return max(sorted(stats), key=score)

    def update(self, context: str, outcome: StrategyOutcome) -> None:
        if outcome.arm not in self.arms:
            raise ValueError(f"unknown arm {outcome.arm}")
        if not outcome.qualified:
            raise ValueError(
                "outcome is not independently verified with complete evidence"
            )
        stats = self._context(context)[outcome.arm]
        stats.pulls += 1
        stats.reward += outcome.reward
        if outcome.cost_usd is not None:
            if outcome.cost_usd < 0:
                raise ValueError("cost cannot be negative")
            stats.cost_total = (stats.cost_total or 0.0) + outcome.cost_usd

    def stats(self, context: str) -> dict[str, dict[str, float | int | None]]:
        return {
            arm: {
                "pulls": item.pulls,
                "mean": item.mean,
                "cost_total": item.cost_total,
            }
            for arm, item in sorted(self._context(context).items())
        }


def replay(
    bandit: ContextualBandit, context: str, outcomes: list[StrategyOutcome]
) -> None:
    for outcome in outcomes:
        bandit.update(context, outcome)
