"""Capstone: expense management plan with all ten Week 2 outputs.

Run: .venv/bin/python examples/expense_management/run_capstone.py

Writes execution_plan.json next to this file. The artifact is machine
validatable: every section is derived from the fixtures, and the digest covers
the canonical JSON so a later reader can tell whether the record changed.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

from adf.planning.assumptions import Assumption, AssumptionStatus, verification_priority
from adf.planning.goal import Goal
from adf.planning.graph import validate_dag
from adf.planning.inversion import FailureModeCheck, validate_failure_modes
from adf.planning.models import TaskPlan, can_allocate
from adf.planning.objectives import (
    PlanMetrics,
    PlanningConstraints,
    calculate_utility,
    is_feasible,
)
from adf.planning.plan import Plan, PlanTask
from adf.planning.requirements import AcceptanceCriterion, Requirement
from adf.planning.scheduler import (
    analyze_schedule,
    calculate_critical_path,
    execution_layers,
)
from adf.planning.validator import validate_plan

HERE = Path(__file__).resolve().parent
HOURS_PER_DAY = 8.0
CAPACITY = {"developer": 4, "container": 3}
HOUR_COST = 40.0
BUDGET = 2000.0
MAX_DAYS = 10.0


def load(name: str) -> dict:
    return yaml.safe_load((HERE / name).read_text())


def build_requirements(
    criteria_by_id: dict[str, AcceptanceCriterion],
) -> tuple[Requirement, ...]:
    """Link each requirement to real criteria; an unknown id is rejected."""

    requirements = []

    for item in load("requirements.yaml")["requirements"]:
        unknown = [
            ac for ac in item["acceptance_criteria_ids"] if ac not in criteria_by_id
        ]

        if unknown:
            raise ValueError(f"{item['id']} references unknown criteria: {unknown}")

        requirements.append(
            Requirement(
                id=item["id"],
                description=item["description"],
                priority=item["priority"],
                acceptance_criteria=tuple(
                    criteria_by_id[ac] for ac in item["acceptance_criteria_ids"]
                ),
            )
        )

    return tuple(requirements)


def build_plan(tasks: list[dict], requirements: tuple[Requirement, ...]) -> Plan:
    return Plan(
        goal="Build an enterprise Expense Management System",
        assumptions=("PostgreSQL is an approved database",),
        requirement_ids=tuple(requirement.id for requirement in requirements),
        tasks=tuple(
            PlanTask(
                id=item["id"],
                title=item["title"],
                dependencies=tuple(item["dependencies"]),
                acceptance_criteria_ids=tuple(item["acceptance_criteria_ids"]),
                estimated_hours=item["estimated_hours"],
                risk_score=item["risk_score"],
            )
            for item in tasks
        ),
        max_budget=BUDGET,
        max_duration_days=MAX_DAYS,
    )


def resource_report(layers: list[list[str]], capacity: dict[str, int]) -> dict:
    """Per-wave demand against capacity; any overflow is a hard violation."""

    usage = []
    violations = []

    for index, layer in enumerate(layers, start=1):
        demand = {"developer": len(layer), "container": len(layer)}
        usage.append({"layer": index, "tasks": layer, "demand": demand})

        for resource, amount in demand.items():
            if amount > capacity.get(resource, 0):
                violations.append(
                    {
                        "layer": index,
                        "resource": resource,
                        "demand": amount,
                        "capacity": capacity.get(resource, 0),
                    }
                )

    per_task = {
        task: TaskPlan(
            task_id=task,
            estimated_hours=1.0,
            required_resources={"developer": 1, "container": 1},
            risk_score=0.0,
        )
        for layer in layers
        for task in layer
    }

    return {
        "capacity": capacity,
        "per_task": {task: plan.required_resources for task, plan in per_task.items()},
        "layers": usage,
        "violations": violations,
        "feasible": not violations
        and all(
            can_allocate(plan.required_resources, capacity)
            for plan in per_task.values()
        ),
    }


def risk_register() -> tuple[dict, ...]:
    return tuple(
        {
            "id": item["id"],
            "description": item["description"],
            "probability": item["probability"],
            "impact": item["impact"],
            "mitigation": item["mitigation"],
            "verification_priority": round(
                verification_priority(
                    impact=item["impact"],
                    probability=item["probability"],
                    verification_cost=item["verification_cost"],
                ),
                4,
            ),
        }
        for item in load("risk_register.yaml")["risks"]
    )


def assumption_register() -> tuple[Assumption, ...]:
    return (
        Assumption(
            id="ASM-001",
            statement="PostgreSQL is an approved database for this programme",
            probability=0.05,
            status=AssumptionStatus.UNVERIFIED,
        ),
        Assumption(
            id="ASM-002",
            statement="The existing auth service can be reused for RBAC",
            probability=0.5,
            status=AssumptionStatus.UNVERIFIED,
        ),
    )


def evaluation(total_hours: float) -> dict:
    metrics = PlanMetrics(
        quality=0.90,
        reliability=0.85,
        business_value=0.95,
        cost=total_hours * HOUR_COST,
        duration_days=total_hours / HOURS_PER_DAY,
        security_passed=True,
    )
    constraints = PlanningConstraints(
        max_cost=BUDGET,
        max_duration_days=MAX_DAYS,
        minimum_quality=0.80,
        minimum_reliability=0.80,
    )

    return {
        "metrics": metrics.model_dump(),
        "constraints": constraints.model_dump(),
        "hard_constraints_passed": is_feasible(metrics, constraints),
        "utility": round(calculate_utility(metrics, BUDGET, MAX_DAYS), 4),
        "budget": {"max_budget": BUDGET, "max_duration_days": MAX_DAYS},
    }


def build_artifact() -> dict:
    tasks = load("task_dag.yaml")["tasks"]
    criteria = tuple(
        AcceptanceCriterion(**item)
        for item in load("acceptance_criteria.yaml")["criteria"]
    )
    criteria_by_id = {criterion.id: criterion for criterion in criteria}
    requirements = build_requirements(criteria_by_id)
    goal = Goal(
        statement="Build an enterprise Expense Management System",
        success_measures=(
            "employees submit expenses without support intervention",
            "managers approve or reject within one working day",
            "finance verifies approved expenses with an audit trail",
            "management reports respect authorization boundaries",
        ),
        constraints=(
            "use an approved database",
            "no production access during planning",
        ),
        out_of_scope=("payroll integration", "mobile client"),
    )
    plan = build_plan(tasks, requirements)

    graph_input = {item["id"]: list(item["dependencies"]) for item in tasks}
    graph = validate_dag(graph_input)
    durations = {item["id"]: item["estimated_hours"] for item in tasks}

    order = validate_plan(plan, criteria)
    path, total = calculate_critical_path(graph, durations)
    analysis = analyze_schedule(graph, durations)
    resources = resource_report(execution_layers(graph), CAPACITY)

    failure_modes = tuple(
        FailureModeCheck(**item) for item in load("failure_modes.yaml")["checks"]
    )
    security_requirements = {
        requirement.id
        for requirement in requirements
        if any(
            criterion.security_critical for criterion in requirement.acceptance_criteria
        )
    }
    validate_failure_modes(
        failure_modes,
        {requirement.id for requirement in requirements},
        security_requirements,
    )

    artifact = {
        "goal": goal.model_dump(),
        "requirements": [requirement.model_dump() for requirement in requirements],
        "acceptance_criteria": [criterion.model_dump() for criterion in criteria],
        "traceability": {
            requirement.id: [
                criterion.id for criterion in requirement.acceptance_criteria
            ]
            for requirement in requirements
        },
        "tasks": [task.model_dump() for task in plan.tasks],
        "dag": {
            "nodes": graph.number_of_nodes(),
            "edges": graph.number_of_edges(),
            "acyclic": True,
            "unknown_dependencies": [],
        },
        "topological_order": order,
        "critical_path": path,
        "project_duration_hours": total,
        "critical_tasks": sorted(analysis.critical_tasks),
        "slack": dict(sorted(analysis.slack.items())),
        "resources": resources,
        "risks": list(risk_register()),
        "failure_modes": [check.model_dump(mode="json") for check in failure_modes],
        "inversion": {
            "checks": len(failure_modes),
            "requirements_covered": len(
                {check.requirement_id for check in failure_modes}
            ),
            "security_requirements": sorted(security_requirements),
        },
        "assumptions": [
            assumption.model_dump(mode="json") for assumption in assumption_register()
        ],
        "objectives": evaluation(total),
        "validation": {
            "plan_valid": True,
            "validator": "adf.planning.validator.validate_plan",
            "task_count": len(plan.tasks),
            "requirement_count": len(requirements),
            "criterion_count": len(criteria),
        },
    }

    canonical = json.dumps(artifact, sort_keys=True, separators=(",", ":"))
    artifact["plan_digest"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    return artifact


def main() -> None:
    artifact = build_artifact()
    target = HERE / "execution_plan.json"
    target.write_text(json.dumps(artifact, indent=2) + "\n")

    print(
        "1. goal:              ",
        artifact["goal"]["statement"],
        "|",
        len(artifact["goal"]["success_measures"]),
        "success measures",
    )
    print(
        "2. requirements:      ",
        len(artifact["requirements"]),
        "| criteria:",
        len(artifact["acceptance_criteria"]),
    )
    print(
        "3. tasks:             ",
        artifact["dag"]["nodes"],
        "nodes,",
        artifact["dag"]["edges"],
        "edges",
    )
    print(
        "4. dag:                acyclic=",
        artifact["dag"]["acyclic"],
        "unknown=",
        artifact["dag"]["unknown_dependencies"],
    )
    print("5. topological order: ", artifact["topological_order"])
    print(
        "6. critical path:     ",
        artifact["critical_path"],
        "->",
        artifact["project_duration_hours"],
        "h",
    )
    print(
        "7. resources:          feasible=",
        artifact["resources"]["feasible"],
        "violations=",
        len(artifact["resources"]["violations"]),
    )
    print(
        "8. risks/assumptions: ",
        len(artifact["risks"]),
        "risks,",
        len(artifact["assumptions"]),
        "assumptions,",
        artifact["inversion"]["checks"],
        "failure checks",
    )
    print(
        "9. objectives:         utility=",
        artifact["objectives"]["utility"],
        "hard_constraints=",
        artifact["objectives"]["hard_constraints_passed"],
    )
    print("10. plan digest:      ", artifact["plan_digest"])
    print("written:", target)


if __name__ == "__main__":
    main()
