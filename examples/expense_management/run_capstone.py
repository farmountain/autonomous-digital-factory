"""Capstone runner for examples/expense_management (Week 2 section 12).

Run: .venv/bin/python examples/expense_management/run_capstone.py
"""

from pathlib import Path

import yaml

from adf.planning.graph import validate_dag
from adf.planning.plan import Plan, PlanTask
from adf.planning.requirements import AcceptanceCriterion
from adf.planning.scheduler import analyze_schedule, calculate_critical_path
from adf.planning.validator import validate_plan

HERE = Path(__file__).resolve().parent


def load(name: str) -> dict:
    return yaml.safe_load((HERE / name).read_text())


def main() -> None:
    tasks = load("task_dag.yaml")["tasks"]
    criteria = tuple(
        AcceptanceCriterion(**item)
        for item in load("acceptance_criteria.yaml")["criteria"]
    )
    requirements = load("requirements.yaml")["requirements"]

    plan = Plan(
        goal="Build an enterprise Expense Management System",
        assumptions=("PostgreSQL is approved",),
        requirement_ids=tuple(req["id"] for req in requirements),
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
        max_budget=2000.0,
        max_duration_days=10.0,
    )

    graph = validate_dag({item["id"]: item["dependencies"] for item in tasks})
    durations = {item["id"]: item["estimated_hours"] for item in tasks}

    order = validate_plan(plan, criteria)
    path, total = calculate_critical_path(graph, durations)
    analysis = analyze_schedule(graph, durations)

    print("topological order:", order)
    print("critical path:", path)
    print("critical duration:", total)
    print("critical tasks:", list(analysis.critical_tasks))
    print("requirements:", len(requirements), "| criteria:", len(criteria))


if __name__ == "__main__":
    main()
