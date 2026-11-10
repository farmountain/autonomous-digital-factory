"""Planning models: per-task estimates and resource capacity checks."""

from pydantic import BaseModel, ConfigDict, Field


class TaskPlan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str

    estimated_hours: float = Field(gt=0)

    required_capabilities: tuple[str, ...] = ()

    required_resources: dict[str, int] = Field(default_factory=dict)

    risk_score: float = Field(ge=0, le=1)


def can_allocate(
    required: dict[str, int],
    capacity: dict[str, int],
) -> bool:
    """Single-task feasibility check against available capacity."""

    for resource, amount in required.items():
        if amount < 0:
            return False
        if amount > capacity.get(resource, 0):
            return False

    return True
