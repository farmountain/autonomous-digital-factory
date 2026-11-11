"""Canary evaluation: promote only on measured evidence.

The policy has explicit minimum samples: with too few observations the verdict is
INSUFFICIENT, never a promotion. A breach at any stage stops the rollout.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class CanaryVerdict(StrEnum):
    CONTINUE = "CONTINUE"
    ROLLOUT = "ROLLOUT"
    HALT = "HALT"
    INSUFFICIENT = "INSUFFICIENT"


@dataclass(frozen=True)
class CanaryPolicy:
    stages: tuple[int, ...] = (10, 50, 100)  # percent of traffic
    max_error_rate: float = 0.01
    min_samples: int = 100

    def __post_init__(self) -> None:
        if not self.stages or tuple(sorted(self.stages)) != self.stages:
            raise ValueError("canary stages must be a sorted non-empty tuple.")
        if self.stages[-1] != 100:
            raise ValueError("canary stages must end at 100 percent.")
        if not 0 < self.max_error_rate < 1:
            raise ValueError("max_error_rate must be within (0, 1).")
        if self.min_samples < 1:
            raise ValueError("min_samples must be positive.")


@dataclass(frozen=True)
class StageResult:
    percent: int
    samples: int
    errors: int

    def __post_init__(self) -> None:
        if self.percent <= 0 or self.percent > 100:
            raise ValueError("percent must be within (0, 100].")
        if self.samples < 0 or self.errors < 0 or self.errors > self.samples:
            raise ValueError("invalid sample/error counts.")

    @property
    def error_rate(self) -> float | None:
        return None if self.samples == 0 else self.errors / self.samples


def evaluate(policy: CanaryPolicy, results: tuple[StageResult, ...]) -> dict:
    if not results:
        return {
            "verdict": CanaryVerdict.INSUFFICIENT.value,
            "stage": None,
            "reason": "no stages measured",
        }

    for result in results:
        if result.error_rate is None or result.samples < policy.min_samples:
            return {
                "verdict": CanaryVerdict.INSUFFICIENT.value,
                "stage": result.percent,
                "reason": f"needs {policy.min_samples} samples, saw {result.samples}",
            }
        if result.error_rate > policy.max_error_rate:
            return {
                "verdict": CanaryVerdict.HALT.value,
                "stage": result.percent,
                "reason": (
                    f"error rate {result.error_rate:.4f} above {policy.max_error_rate}"
                ),
            }

    last = results[-1]
    verdict = CanaryVerdict.ROLLOUT if last.percent == 100 else CanaryVerdict.CONTINUE
    return {"verdict": verdict.value, "stage": last.percent, "reason": "within policy"}
