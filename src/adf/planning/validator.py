"""Deterministic plan validation (Week 2 section 10.4).

An LLM producing schema-valid JSON does not make the plan correct; every
structural claim is re-checked here.
"""

from collections.abc import Iterable

from adf.planning.graph import topological_sort, validate_dag
from adf.planning.plan import Plan
from adf.planning.requirements import AcceptanceCriterion

HOURS_PER_DAY = 8.0


class PlanValidationError(Exception):
    pass


def validate_plan(
    plan: Plan,
    criteria: Iterable[AcceptanceCriterion] = (),
) -> list[str]:
    """Return the topological order, or raise on any invalid plan.

    ``criteria`` is optional; when supplied it also checks that every referenced
    acceptance criterion exists and that security-critical criteria are covered.
    The time budget uses an 8-hour working day over ``max_duration_days``.
    """

    task_ids = {task.id for task in plan.tasks}

    if len(task_ids) != len(plan.tasks):
        raise PlanValidationError("Duplicate task IDs.")

    graph_input: dict[str, list[str]] = {}

    for task in plan.tasks:
        unknown = set(task.dependencies) - task_ids

        if unknown:
            raise PlanValidationError(
                f"Unknown dependencies for {task.id}: {sorted(unknown)}"
            )

        graph_input[task.id] = list(task.dependencies)

    graph = validate_dag(graph_input)

    if not set(plan.requirement_ids):
        raise PlanValidationError("Plan must include requirements.")

    acceptance_ids = {
        criterion_id
        for task in plan.tasks
        for criterion_id in task.acceptance_criteria_ids
    }

    if not acceptance_ids:
        raise PlanValidationError("Plan has no acceptance criteria mapping.")

    criteria = tuple(criteria)

    if criteria:
        known = {criterion.id for criterion in criteria}
        missing = acceptance_ids - known

        if missing:
            raise PlanValidationError(
                f"Plan references an unknown acceptance criterion: {sorted(missing)[0]}"
            )

        security = {
            criterion.id for criterion in criteria if criterion.security_critical
        }
        uncovered = security - acceptance_ids

        if uncovered:
            raise PlanValidationError(
                "Plan does not cover security-critical acceptance criteria: "
                f"{sorted(uncovered)}"
            )

    total_hours = sum(task.estimated_hours for task in plan.tasks)
    max_hours = plan.max_duration_days * HOURS_PER_DAY

    if total_hours > max_hours:
        raise PlanValidationError(
            f"Plan exceeds the time budget: {total_hours}h > {max_hours}h"
        )

    return topological_sort(graph)
