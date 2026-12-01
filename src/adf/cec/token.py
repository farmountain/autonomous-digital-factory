"""Token efficiency and context-compression safety (W13-L11).

Efficiency is verified capabilities per token, not tokens saved. A compression
check requires the engineering state (task, constraints, failed tests, next
action) to survive unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Efficiency:
    input_tokens: int
    output_tokens: int
    verified_capabilities: int

    def __post_init__(self) -> None:
        if min(self.input_tokens, self.output_tokens, self.verified_capabilities) < 0:
            raise ValueError("counts cannot be negative")

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    @property
    def per_1k_tokens(self) -> float:
        if self.total_tokens == 0:
            return 0.0
        return self.verified_capabilities * 1000 / self.total_tokens


@dataclass(frozen=True)
class ABComparison:
    control: Efficiency
    treatment: Efficiency

    @property
    def improvement(self) -> float:
        if self.control.per_1k_tokens == 0:
            return 0.0
        return self.treatment.per_1k_tokens / self.control.per_1k_tokens - 1.0


def compression_preserves(before: dict, after: dict) -> tuple[bool, tuple[str, ...]]:
    required = ("task_id", "constraints", "failed_tests", "next_action")
    missing = [key for key in required if after.get(key) != before.get(key)]
    return (not missing, tuple(f"{key} changed or lost" for key in missing))
