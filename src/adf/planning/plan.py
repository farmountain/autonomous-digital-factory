"""Plan schema produced by a candidate generator (Week 2 section 10)."""

from pydantic import BaseModel, ConfigDict, Field


class PlanTask(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    id: str

    title: str = Field(min_length=3)

    description: str = ""

    dependencies: tuple[str, ...] = ()

    acceptance_criteria_ids: tuple[str, ...] = ()

    estimated_hours: float = Field(gt=0)

    risk_score: float = Field(ge=0, le=1)


class Plan(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    goal: str = Field(min_length=5)

    assumptions: tuple[str, ...] = ()

    requirement_ids: tuple[str, ...] = ()

    tasks: tuple[PlanTask, ...] = Field(min_length=1)

    max_budget: float = Field(gt=0)

    max_duration_days: float = Field(gt=0)
