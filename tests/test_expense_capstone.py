import hashlib
import json
import sys
from pathlib import Path

import pytest
import yaml

from adf.planning.graph import DependencyCycleError, validate_dag
from adf.planning.plan import Plan, PlanTask
from adf.planning.requirements import AcceptanceCriterion
from adf.planning.scheduler import calculate_critical_path
from adf.planning.validator import PlanValidationError, validate_plan

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "expense_management"


def load(name: str) -> dict:
    return yaml.safe_load((EXAMPLES / name).read_text())


def criteria() -> tuple[AcceptanceCriterion, ...]:
    return tuple(
        AcceptanceCriterion(**item)
        for item in load("acceptance_criteria.yaml")["criteria"]
    )


def build_plan(**overrides) -> Plan:
    tasks = tuple(
        PlanTask(
            id=item["id"],
            title=item["title"],
            dependencies=tuple(item["dependencies"]),
            acceptance_criteria_ids=tuple(item["acceptance_criteria_ids"]),
            estimated_hours=item["estimated_hours"],
            risk_score=item["risk_score"],
        )
        for item in load("task_dag.yaml")["tasks"]
    )
    requirements = load("requirements.yaml")["requirements"]

    fields = {
        "goal": "Build an enterprise Expense Management System",
        "assumptions": ("PostgreSQL is approved",),
        "requirement_ids": tuple(req["id"] for req in requirements),
        "tasks": tasks,
        "max_budget": 2000.0,
        "max_duration_days": 10.0,
    }
    fields.update(overrides)
    return Plan(**fields)


def dag() -> dict[str, list[str]]:
    return {
        item["id"]: list(item["dependencies"])
        for item in load("task_dag.yaml")["tasks"]
    }


def test_reference_dag_has_twelve_tasks():
    graph = validate_dag(dag())

    assert graph.number_of_nodes() == 12


def test_critical_path_is_44_hours():
    graph = validate_dag(dag())
    durations = {
        item["id"]: item["estimated_hours"] for item in load("task_dag.yaml")["tasks"]
    }

    path, total = calculate_critical_path(graph, durations)

    assert path == ["T1", "T4", "T5", "T6", "T9", "T10", "T12"]
    assert total == 44


def test_plan_validates_and_returns_a_full_order():
    order = validate_plan(build_plan(), criteria())

    assert len(order) == 12
    assert order[0] == "T1"
    assert order[-1] == "T12"


def test_every_acceptance_criterion_is_covered_by_a_task():
    plan = build_plan()
    covered = {ac for task in plan.tasks for ac in task.acceptance_criteria_ids}

    assert covered == {criterion.id for criterion in criteria()}


def test_every_requirement_has_acceptance_criteria():
    for requirement in load("requirements.yaml")["requirements"]:
        assert requirement["acceptance_criteria_ids"]


def test_every_risk_has_a_mitigation():
    for risk in load("risk_register.yaml")["risks"]:
        assert risk["mitigation"]


def test_cycle_is_rejected():
    broken = {"T1": ["T3"], "T2": ["T1"], "T3": ["T2"]}

    with pytest.raises(DependencyCycleError):
        validate_dag(broken)


def test_unknown_dependency_is_rejected():
    broken = build_plan(
        tasks=(
            PlanTask(id="T1", title="Task one", estimated_hours=1, risk_score=0.1),
            PlanTask(
                id="T2",
                title="Task two",
                dependencies=("GHOST",),
                estimated_hours=1,
                risk_score=0.1,
                acceptance_criteria_ids=("AC-001",),
            ),
        )
    )

    with pytest.raises(PlanValidationError, match="Unknown dependencies"):
        validate_plan(broken)


def test_duplicate_task_id_is_rejected():
    broken = build_plan(
        tasks=(
            PlanTask(id="T1", title="Task one", estimated_hours=1, risk_score=0.1),
            PlanTask(
                id="T1", title="Task one again", estimated_hours=1, risk_score=0.1
            ),
        )
    )

    with pytest.raises(PlanValidationError, match="Duplicate task IDs"):
        validate_plan(broken)


def test_plan_without_security_coverage_is_rejected():
    weakened = tuple(
        task.model_copy(
            update={
                "acceptance_criteria_ids": tuple(
                    ac
                    for ac in task.acceptance_criteria_ids
                    if ac not in {"AC-003", "AC-004", "AC-005"}
                )
            }
        )
        for task in build_plan().tasks
    )

    with pytest.raises(PlanValidationError, match="security-critical"):
        validate_plan(build_plan(tasks=weakened), criteria())


def test_over_budget_plan_is_rejected():
    with pytest.raises(PlanValidationError, match="time budget"):
        validate_plan(build_plan(max_duration_days=2.0))


EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples" / "expense_management"
sys.path.insert(0, str(EXAMPLES_DIR))

import run_capstone  # noqa: E402


@pytest.fixture(scope="module")
def artifact() -> dict:
    return run_capstone.build_artifact()


def test_capstone_emits_all_ten_outputs(artifact):
    for section in (
        "goal",
        "requirements",
        "acceptance_criteria",
        "traceability",
        "tasks",
        "dag",
        "topological_order",
        "critical_path",
        "project_duration_hours",
        "critical_tasks",
        "slack",
        "resources",
        "risks",
        "assumptions",
        "objectives",
        "validation",
    ):
        assert section in artifact


def test_capstone_digest_covers_the_artifact(artifact):
    without_digest = {k: v for k, v in artifact.items() if k != "plan_digest"}
    canonical = json.dumps(without_digest, sort_keys=True, separators=(",", ":"))

    assert artifact["plan_digest"] == hashlib.sha256(canonical.encode()).hexdigest()


def test_capstone_records_a_verified_schedule(artifact):
    assert artifact["project_duration_hours"] == 44
    assert artifact["critical_path"] == ["T1", "T4", "T5", "T6", "T9", "T10", "T12"]
    assert artifact["dag"] == {
        "nodes": 12,
        "edges": 26,
        "acyclic": True,
        "unknown_dependencies": [],
    }
    assert artifact["validation"]["plan_valid"] is True


def test_capstone_traceability_points_at_real_criteria(artifact):
    known = {criterion["id"] for criterion in artifact["acceptance_criteria"]}

    for requirement_id, criterion_ids in artifact["traceability"].items():
        assert criterion_ids, requirement_id
        assert set(criterion_ids) <= known


def test_capstone_objectives_are_evaluated(artifact):
    objectives = artifact["objectives"]

    assert objectives["hard_constraints_passed"] is True
    assert 0 <= objectives["utility"] <= 1
    assert objectives["metrics"]["cost"] <= objectives["constraints"]["max_cost"]


def test_resources_are_feasible_at_layer_capacity(artifact):
    resources = artifact["resources"]

    assert resources["feasible"] is True
    assert resources["violations"] == []


def test_resource_overflow_is_reported_not_ignored():
    report = run_capstone.resource_report([["T1", "T2"], ["T3"]], {"developer": 1})

    assert report["feasible"] is False
    assert report["violations"][0]["layer"] == 1
    assert report["violations"][0]["resource"] == "developer"


def test_dangling_requirement_criterion_is_rejected():
    by_id = {criterion.id: criterion for criterion in criteria()}
    without_001 = {key: value for key, value in by_id.items() if key != "AC-001"}

    with pytest.raises(ValueError, match="unknown criteria"):
        run_capstone.build_requirements(without_001)


def test_capstone_covers_every_requirement_with_a_failure_mode(artifact):
    requirement_ids = {requirement["id"] for requirement in artifact["requirements"]}
    covered = {check["requirement_id"] for check in artifact["failure_modes"]}

    assert covered == requirement_ids
    assert set(artifact["inversion"]["security_requirements"]) <= covered

    for check in artifact["failure_modes"]:
        assert check["detection_method"].strip()
        assert check["verification_criterion"].strip()

        if check["severity"] in {"HIGH", "CRITICAL"}:
            assert check["prevention_or_mitigation"].strip()
