"""Requirement and acceptance-criteria models (Week 2 section 6)."""

from pydantic import BaseModel, ConfigDict, Field


class AcceptanceCriterion(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    id: str

    given: str

    when: str

    then: str

    verification_method: str

    measurable: bool = True

    security_critical: bool = False


class Requirement(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    id: str

    description: str = Field(min_length=5)

    priority: str

    acceptance_criteria: tuple[AcceptanceCriterion, ...] = Field(min_length=1)
