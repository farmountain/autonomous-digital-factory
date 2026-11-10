"""Multi-objective utility and hard constraints (Week 2 section 7)."""

from pydantic import BaseModel, ConfigDict, Field


class PlanMetrics(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    quality: float = Field(ge=0, le=1)

    reliability: float = Field(ge=0, le=1)

    business_value: float = Field(ge=0, le=1)

    cost: float = Field(ge=0)

    duration_days: float = Field(gt=0)

    security_passed: bool


class PlanningConstraints(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    max_cost: float = Field(gt=0)

    max_duration_days: float = Field(gt=0)

    minimum_quality: float = Field(ge=0, le=1)

    minimum_reliability: float = Field(ge=0, le=1)


def is_feasible(
    metrics: PlanMetrics,
    constraints: PlanningConstraints,
) -> bool:
    """Hard constraints: a failed one cannot be compensated by a good score."""

    return (
        metrics.security_passed
        and metrics.cost <= constraints.max_cost
        and metrics.duration_days <= constraints.max_duration_days
        and metrics.quality >= constraints.minimum_quality
        and metrics.reliability >= constraints.minimum_reliability
    )


def calculate_utility(
    metrics: PlanMetrics,
    max_cost: float,
    max_duration: float,
) -> float:
    """Weighted utility over normalised metrics; soft objectives only."""

    if max_cost <= 0 or max_duration <= 0:
        raise ValueError("Normalization limits must be positive.")

    normalized_cost = min(metrics.cost / max_cost, 1.0)
    normalized_duration = min(metrics.duration_days / max_duration, 1.0)

    return (
        0.30 * metrics.quality
        + 0.30 * metrics.reliability
        + 0.20 * metrics.business_value
        - 0.10 * normalized_cost
        - 0.10 * normalized_duration
    )
