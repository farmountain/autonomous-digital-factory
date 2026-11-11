"""Independent verification implementation (W4-V1, L2 + L3).

This module deliberately does not import `adf.planning.validator`,
`adf.planning.graph`, `adf.planning.delta` or `adf.planning.specification`'s
checks. It re-derives every rule from the serialized specification and plan, so
a defect in the planner's validator cannot accept an invalid plan here.

Shared *schemas* are allowed; shared *validation logic* is not.
"""

from __future__ import annotations

import networkx as nx

from adf.verifier.contract import (
    VERIFIER_VERSION,
    VerifierIssue,
    VerifierRequest,
    VerifierResult,
    canonical_digest,
)

HOURS_PER_DAY = 8.0
SECRET_KEYS = ("goal", "tasks", "requirement_ids", "max_budget", "max_duration_days")


def _issue(code: str, message: str, **refs: str | None) -> VerifierIssue:
    return VerifierIssue(code=code, message=message, **refs)


def _check_digest(
    payload: dict, claimed: str | None, code: str, label: str
) -> list[VerifierIssue]:
    actual = canonical_digest(payload)

    if claimed is not None and claimed != actual:
        return [
            _issue(
                code,
                f"{label} digest mismatch: claimed {claimed[:12]}, "
                f"actual {actual[:12]}",
            )
        ]

    return []


def _check_structure(plan: dict) -> list[VerifierIssue]:
    issues: list[VerifierIssue] = []

    tasks = plan.get("tasks")

    if not isinstance(tasks, list) or not tasks:
        return [_issue("NO_TASKS", "Plan has no tasks.")]

    seen: set[str] = set()

    for index, task in enumerate(tasks):
        if not isinstance(task, dict):
            issues.append(
                _issue("MALFORMED_TASK", f"Task at index {index} is not an object.")
            )
            continue

        task_id = task.get("id")
        if not isinstance(task_id, str) or not task_id.strip():
            issues.append(
                _issue("TASK_ID_INVALID", f"Task at index {index} has no id.")
            )
            continue

        if task_id in seen:
            issues.append(
                _issue(
                    "DUPLICATE_TASK_ID",
                    f"Duplicate task ID {task_id}.",
                    task_id=task_id,
                )
            )
        seen.add(task_id)

        hours = task.get("estimated_hours")
        if not isinstance(hours, (int, float)) or hours <= 0:
            issues.append(
                _issue(
                    "TASK_HOURS_INVALID",
                    f"Task {task_id} has invalid hours: {hours!r}.",
                    task_id=task_id,
                )
            )

        risk = task.get("risk_score")
        if not isinstance(risk, (int, float)) or not 0 <= risk <= 1:
            issues.append(
                _issue(
                    "TASK_RISK_INVALID",
                    f"Task {task_id} has invalid risk score: {risk!r}.",
                    task_id=task_id,
                )
            )

    return issues


def _check_graph(plan: dict) -> list[VerifierIssue]:
    issues: list[VerifierIssue] = []
    tasks = plan.get("tasks") or []
    ids = {task.get("id") for task in tasks if isinstance(task, dict)}
    graph = nx.DiGraph()

    for task in tasks:
        if not isinstance(task, dict):
            continue

        task_id = task.get("id")
        graph.add_node(task_id)

        for dependency in task.get("dependencies") or []:
            if dependency not in ids:
                issues.append(
                    _issue(
                        "UNKNOWN_DEPENDENCY",
                        f"Task {task_id} depends on undefined task {dependency}.",
                        task_id=task_id,
                    )
                )
                continue

            if dependency == task_id:
                issues.append(
                    _issue(
                        "SELF_DEPENDENCY",
                        f"Task {task_id} depends on itself.",
                        task_id=task_id,
                    )
                )
                continue

            graph.add_edge(dependency, task_id)

    if not nx.is_directed_acyclic_graph(graph):
        issues.append(_issue("CYCLE", "Task dependency graph contains a cycle."))

    return issues


def _check_scope(plan: dict, specification: dict) -> list[VerifierIssue]:
    issues: list[VerifierIssue] = []
    goal = specification.get("goal") or {}

    if plan.get("goal") != goal.get("statement"):
        issues.append(
            _issue(
                "GOAL_CHANGED",
                f"Plan goal {plan.get('goal')!r} does not match the frozen goal.",
            )
        )

    frozen_requirements = {
        requirement["id"] for requirement in specification.get("requirements") or []
    }
    plan_requirements = set(plan.get("requirement_ids") or [])

    for requirement_id in sorted(frozen_requirements - plan_requirements):
        issues.append(
            _issue(
                "SCOPE_REDUCTION",
                f"Plan dropped requirement {requirement_id}.",
                requirement_id=requirement_id,
            )
        )

    for requirement_id in sorted(plan_requirements - frozen_requirements):
        issues.append(
            _issue(
                "REQUIREMENT_OUTSIDE_SPEC",
                f"Plan added requirement {requirement_id}.",
                requirement_id=requirement_id,
            )
        )

    if plan.get("max_budget", 0) > specification.get("max_budget", 0):
        issues.append(
            _issue(
                "CONSTRAINT_LOOSENED",
                f"Plan budget {plan.get('max_budget')} exceeds the frozen maximum.",
            )
        )

    if plan.get("max_duration_days", 0) > specification.get("max_duration_days", 0):
        issues.append(
            _issue(
                "CONSTRAINT_LOOSENED",
                "Plan duration limit exceeds the frozen maximum.",
            )
        )

    return issues


def _check_coverage(plan: dict, specification: dict) -> list[VerifierIssue]:
    issues: list[VerifierIssue] = []
    criteria = {
        criterion["id"]: criterion for criterion in specification.get("criteria") or []
    }
    referenced: set[str] = set()

    for task in plan.get("tasks") or []:
        if not isinstance(task, dict):
            continue
        for criterion_id in task.get("acceptance_criteria_ids") or []:
            referenced.add(criterion_id)

            if criterion_id not in criteria:
                issues.append(
                    _issue(
                        "UNKNOWN_CRITERION",
                        f"Task {task.get('id')} references unknown criterion "
                        f"{criterion_id}.",
                        criterion_id=criterion_id,
                        task_id=task.get("id"),
                    )
                )

    for criterion_id, criterion in criteria.items():
        if criterion_id not in referenced:
            issues.append(
                _issue(
                    "AC_COVERAGE",
                    f"Acceptance criterion {criterion_id} is not covered by any task.",
                    criterion_id=criterion_id,
                )
            )

        if criterion.get("security_critical") and criterion_id not in referenced:
            issues.append(
                _issue(
                    "SECURITY_COVERAGE",
                    f"Security-critical criterion {criterion_id} is not covered.",
                    criterion_id=criterion_id,
                )
            )

    # Traceability: a task may only claim criteria owned by requirements the plan
    # lists, and each listed requirement's criteria must be exercised.
    owners: dict[str, set[str]] = {}

    for requirement in specification.get("requirements") or []:
        for criterion in requirement.get("acceptance_criteria") or []:
            owners.setdefault(criterion["id"], set()).add(requirement["id"])

    listed = set(plan.get("requirement_ids") or [])

    for criterion_id in sorted(referenced):
        if criterion_id in owners and not (owners[criterion_id] & listed):
            issues.append(
                _issue(
                    "TRACEABILITY",
                    f"Criterion {criterion_id} belongs to a requirement "
                    "the plan did not list.",
                    criterion_id=criterion_id,
                )
            )

    return issues


def _check_budget(plan: dict, specification: dict) -> list[VerifierIssue]:
    tasks = [task for task in (plan.get("tasks") or []) if isinstance(task, dict)]
    total_hours = sum(
        task.get("estimated_hours", 0)
        for task in tasks
        if isinstance(task.get("estimated_hours"), (int, float))
    )
    max_hours = plan.get("max_duration_days", 0) * HOURS_PER_DAY

    if total_hours > max_hours:
        return [
            _issue(
                "TIME_BUDGET",
                f"Plan needs {total_hours}h but allows {max_hours}h.",
            )
        ]

    if max_hours > specification.get("max_duration_days", 0) * HOURS_PER_DAY:
        return [
            _issue("CONSTRAINT_LOOSENED", "Plan exceeds the frozen duration limit.")
        ]

    return []


def verify(request: VerifierRequest) -> VerifierResult:
    """Run every independent check and return structured results."""

    plan = request.plan
    specification = request.specification
    issues: list[VerifierIssue] = []
    checks: list[str] = []

    issues += _check_digest(plan, request.plan_digest, "PLAN_DIGEST_MISMATCH", "Plan")
    checks.append("plan_digest")

    issues += _check_digest(
        specification, request.spec_digest, "SPEC_DIGEST_MISMATCH", "Specification"
    )
    checks.append("spec_digest")

    issues += _check_structure(plan)
    checks.append("structure")

    issues += _check_graph(plan)
    checks.append("graph")

    issues += _check_scope(plan, specification)
    checks.append("scope")

    issues += _check_coverage(plan, specification)
    checks.append("coverage")

    issues += _check_budget(plan, specification)
    checks.append("budget")

    return VerifierResult(
        ok=not issues,
        issues=tuple(issues),
        checks_run=tuple(checks),
        plan_digest=request.plan_digest,
        spec_digest=request.spec_digest,
        verifier_version=VERIFIER_VERSION,
    )
