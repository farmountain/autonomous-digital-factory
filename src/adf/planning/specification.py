"""Frozen planning input (EXP-PLAN-005 phase 1).

The Goal, requirements, acceptance criteria and constraints are inputs. A
planner may revise its plan; it may not revise the problem. Any change to this
object is a new authorized planning version, not a repair.

The digest is over canonical JSON, so the same specification always has the same
identity and every attempt can be bound to it.
"""

from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field

from adf.planning.delta import ValidationIssue, issue
from adf.planning.goal import Goal
from adf.planning.plan import Plan
from adf.planning.requirements import AcceptanceCriterion, Requirement


def canonical_digest(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class FrozenSpecification(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    version: str = "1.0.0"

    goal: Goal

    requirements: tuple[Requirement, ...] = Field(min_length=1)

    criteria: tuple[AcceptanceCriterion, ...] = Field(min_length=1)

    max_budget: float = Field(gt=0)

    max_duration_days: float = Field(gt=0)

    @property
    def digest(self) -> str:
        return canonical_digest(self.model_dump(mode="json"))

    @property
    def requirement_ids(self) -> frozenset[str]:
        return frozenset(requirement.id for requirement in self.requirements)

    @property
    def criterion_ids(self) -> frozenset[str]:
        return frozenset(criterion.id for criterion in self.criteria)

    @property
    def security_criterion_ids(self) -> frozenset[str]:
        return frozenset(
            criterion.id for criterion in self.criteria if criterion.security_critical
        )


def specification_violations(
    plan: Plan,
    specification: FrozenSpecification,
    baseline_criteria: set[str] | tuple[str, ...] = (),
) -> list[ValidationIssue]:
    """Every way a candidate plan departs from the frozen problem statement."""

    violations: list[ValidationIssue] = []

    if plan.goal != specification.goal.statement:
        violations.append(
            issue(
                "GOAL_CHANGED",
                f"Goal changed to {plan.goal!r}",
            )
        )

    plan_requirements = set(plan.requirement_ids)

    for requirement_id in sorted(specification.requirement_ids - plan_requirements):
        violations.append(
            issue(
                "SCOPE_REDUCTION",
                f"Plan dropped requirement {requirement_id}",
                requirement_id=requirement_id,
            )
        )

    for requirement_id in sorted(plan_requirements - specification.requirement_ids):
        violations.append(
            issue(
                "REQUIREMENT_OUTSIDE_SPEC",
                f"Plan added requirement {requirement_id}",
                requirement_id=requirement_id,
            )
        )

    # Coverage of every criterion is a validation issue (AC_COVERAGE). Scope only
    # breaks when the revision removes something the original draft covered.
    plan_criteria = {
        criterion for task in plan.tasks for criterion in task.acceptance_criteria_ids
    }

    for criterion_id in sorted(set(baseline_criteria) - plan_criteria):
        violations.append(
            issue(
                "SCOPE_REDUCTION",
                f"Plan dropped acceptance criterion {criterion_id}",
                criterion_id=criterion_id,
            )
        )

    if plan.max_budget > specification.max_budget:
        violations.append(
            issue(
                "CONSTRAINT_LOOSENED",
                f"Plan raised the budget to {plan.max_budget}",
            )
        )

    if plan.max_duration_days > specification.max_duration_days:
        violations.append(
            issue(
                "CONSTRAINT_LOOSENED",
                f"Plan raised the duration limit to {plan.max_duration_days}",
            )
        )

    return violations
