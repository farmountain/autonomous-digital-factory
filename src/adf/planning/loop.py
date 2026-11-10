"""Bounded planning loop (Week 2 section 11.2).

The generator is injected, so the core never depends on one model vendor. Only
validation failures are retried; generator exceptions (timeouts, schema errors)
propagate to the caller to be classified there.
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PlanningBudget:
    max_iterations: int = 3

    def __post_init__(self) -> None:
        if self.max_iterations < 1:
            raise ValueError("max_iterations must be at least 1.")


@dataclass(frozen=True)
class PlanningResult:
    status: str
    iterations: int
    plan: Any
    reason: str


def run_planning_loop(
    generate_plan,
    validate_plan,
    budget: PlanningBudget,
) -> PlanningResult:
    last_error: Exception | None = None

    for attempt in range(1, budget.max_iterations + 1):
        plan = generate_plan(attempt)

        try:
            validate_plan(plan)
        except Exception as error:  # noqa: BLE001 - bounded retry on invalid plans
            last_error = error
            continue

        return PlanningResult(
            status="READY",
            iterations=attempt,
            plan=plan,
            reason="Plan validation passed.",
        )

    return PlanningResult(
        status="REQUIRES_HUMAN_REVIEW",
        iterations=budget.max_iterations,
        plan=None,
        reason=str(last_error) if last_error else "Maximum iterations reached.",
    )
