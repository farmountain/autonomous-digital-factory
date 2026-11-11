"""Deterministic plan validation (Week 2 section 10.4).

An LLM producing schema-valid JSON does not make the plan correct; every
structural claim is re-checked here. ``collect_plan_issues`` returns structured
issues for delta analysis; ``validate_plan`` raises the first of them so existing
callers keep their contract.
"""

from collections.abc import Iterable

from adf.planning.delta import ValidationIssue, issue
from adf.planning.graph import (
    DependencyCycleError,
    UnknownDependencyError,
    topological_sort,
    validate_dag,
)
from adf.planning.plan import Plan
from adf.planning.requirements import AcceptanceCriterion

HOURS_PER_DAY = 8.0


class PlanValidationError(Exception):
    pass


def collect_plan_issues(
    plan: Plan,
    criteria: Iterable[AcceptanceCriterion] = (),
) -> list[ValidationIssue]:
    """Return every structural problem, in a stable order."""

    issues: list[ValidationIssue] = []

    seen: set[str] = set()
    duplicate: str | None = None

    for task in plan.tasks:
        if task.id in seen and duplicate is None:
            duplicate = task.id
        seen.add(task.id)

    if duplicate is not None:
        issues.append(
            issue("DUPLICATE_TASK_ID", "Duplicate task IDs.", task_id=duplicate)
        )

    task_ids = {task.id for task in plan.tasks}
    graph_input: dict[str, list[str]] = {}

    for task in plan.tasks:
        unknown = set(task.dependencies) - task_ids

        if unknown:
            issues.append(
                issue(
                    "UNKNOWN_DEPENDENCY",
                    f"Unknown dependencies for {task.id}: {sorted(unknown)}",
                    task_id=task.id,
                )
            )

        graph_input[task.id] = list(task.dependencies)

    try:
        validate_dag(graph_input)
    except DependencyCycleError as error:
        issues.append(issue("CYCLE", str(error)))
    except UnknownDependencyError:
        # Unknown edges are reported per task; still look for a cycle in the
        # known subgraph, otherwise one defect hides the other.
        known_graph = {
            task_id: [dep for dep in deps if dep in task_ids]
            for task_id, deps in graph_input.items()
        }

        try:
            validate_dag(known_graph)
        except DependencyCycleError as error:
            issues.append(issue("CYCLE", str(error)))

    if not set(plan.requirement_ids):
        issues.append(issue("NO_REQUIREMENTS", "Plan must include requirements."))

    acceptance_ids = {
        criterion_id
        for task in plan.tasks
        for criterion_id in task.acceptance_criteria_ids
    }

    if not acceptance_ids:
        issues.append(
            issue("NO_ACCEPTANCE_CRITERIA", "Plan has no acceptance criteria mapping.")
        )

    criteria = tuple(criteria)

    if criteria and acceptance_ids:
        known = {criterion.id for criterion in criteria}
        missing = acceptance_ids - known

        for criterion_id in sorted(missing):
            issues.append(
                issue(
                    "UNKNOWN_CRITERION",
                    f"Plan references an unknown acceptance criterion: {criterion_id}",
                    criterion_id=criterion_id,
                )
            )

        security = {
            criterion.id for criterion in criteria if criterion.security_critical
        }
        uncovered = security - acceptance_ids

        for criterion_id in sorted(uncovered):
            issues.append(
                issue(
                    "SECURITY_COVERAGE",
                    "Plan does not cover security-critical acceptance criteria: "
                    f"{sorted(uncovered)}",
                    criterion_id=criterion_id,
                )
            )

        uncovered_all = known - acceptance_ids

        for criterion_id in sorted(uncovered_all):
            issues.append(
                issue(
                    "AC_COVERAGE",
                    f"Plan does not cover acceptance criterion {criterion_id}",
                    criterion_id=criterion_id,
                )
            )

    total_hours = sum(task.estimated_hours for task in plan.tasks)
    max_hours = plan.max_duration_days * HOURS_PER_DAY

    if total_hours > max_hours:
        issues.append(
            issue(
                "TIME_BUDGET",
                f"Plan exceeds the time budget: {total_hours}h > {max_hours}h",
            )
        )

    return issues


def validate_plan(
    plan: Plan,
    criteria: Iterable[AcceptanceCriterion] = (),
) -> list[str]:
    """Return the topological order, or raise on the first invalid claim.

    ``criteria`` is optional; when supplied it also checks that every referenced
    acceptance criterion exists and that security-critical criteria are covered.
    The time budget uses an 8-hour working day over ``max_duration_days``.
    """

    issues = collect_plan_issues(plan, criteria)

    if issues:
        first = issues[0]

        if first.code == "CYCLE":
            raise DependencyCycleError(first.message)

        raise PlanValidationError(first.message)

    graph = validate_dag({task.id: list(task.dependencies) for task in plan.tasks})

    return topological_sort(graph)
