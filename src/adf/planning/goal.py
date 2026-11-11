"""Structured business goal (Week 2 section 6).

A goal is not a sentence: it carries the success measures that will later be
mapped to requirements, the constraints that bound the plan, and what is
explicitly out of scope. A planner that cannot state these cannot be validated
against them.
"""

from pydantic import BaseModel, ConfigDict, Field


class Goal(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    statement: str = Field(min_length=10)

    success_measures: tuple[str, ...] = Field(min_length=1)

    constraints: tuple[str, ...] = ()

    out_of_scope: tuple[str, ...] = ()

    def uncovered_measures(self, measure_ids: dict[str, str]) -> tuple[str, ...]:
        """Return success measures no requirement claims.

        ``measure_ids`` maps a success measure to the requirement that owns it.
        """
        return tuple(
            measure for measure in self.success_measures if measure not in measure_ids
        )
