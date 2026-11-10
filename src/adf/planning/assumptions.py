"""Assumption register and verification priority (Week 2 section 8)."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AssumptionStatus(StrEnum):
    UNVERIFIED = "UNVERIFIED"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"


class Assumption(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    id: str

    statement: str = Field(min_length=5)

    probability: float = Field(ge=0, le=1)

    evidence_refs: tuple[str, ...] = ()

    status: AssumptionStatus = AssumptionStatus.UNVERIFIED

    @model_validator(mode="after")
    def confirmed_requires_evidence(self) -> "Assumption":
        """CONFIRMED means evidenced; a guess stays UNVERIFIED."""

        if self.status is AssumptionStatus.CONFIRMED and not self.evidence_refs:
            raise ValueError(
                "A CONFIRMED assumption needs at least one evidence reference."
            )

        return self


def verification_priority(
    impact: float,
    probability: float,
    verification_cost: float,
) -> float:
    """impact * uncertainty / verification_cost, with uncertainty = 1-|2p-1|."""

    if not 0 <= impact <= 1:
        raise ValueError("Impact must be within [0, 1].")

    if not 0 <= probability <= 1:
        raise ValueError("Probability must be within [0, 1].")

    if verification_cost <= 0:
        raise ValueError("Verification cost must be positive.")

    uncertainty = 1 - abs(2 * probability - 1)

    return impact * uncertainty / verification_cost
