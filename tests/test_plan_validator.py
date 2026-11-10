import pytest

from adf.planning.graph import DependencyCycleError
from adf.planning.plan import Plan, PlanTask
from adf.planning.requirements import AcceptanceCriterion
from adf.planning.validator import PlanValidationError, validate_plan


def task(task_id: str, deps=(), acs=("AC-001",), hours=4.0, risk=0.1) -> PlanTask:
    return PlanTask(
        id=task_id,
        title=f"Task {task_id}",
        description="A task",
        dependencies=tuple(deps),
        acceptance_criteria_ids=tuple(acs),
        estimated_hours=hours,
        risk_score=risk,
    )


def build_plan(**overrides) -> Plan:
    fields = {
        "goal": "Build an expense management system",
        "assumptions": ("PostgreSQL is approved",),
        "requirement_ids": ("REQ-001",),
        "tasks": (
            task("T1"),
            task("T2", deps=("T1",)),
            task("T3", deps=("T1",)),
            task("T4", deps=("T2", "T3")),
        ),
        "max_budget": 2000.0,
        "max_duration_days": 10.0,
    }
    fields.update(overrides)
    return Plan(**fields)


def criteria() -> tuple[AcceptanceCriterion, ...]:
    return (
        AcceptanceCriterion(
            id="AC-001",
            given="A valid request",
            when="Submitted",
            then="HTTP 201",
            verification_method="integration test",
        ),
    )


def test_valid_plan_returns_topological_order():
    order = validate_plan(build_plan())

    assert order[0] == "T1"
    assert order[-1] == "T4"


def test_duplicate_task_ids_are_rejected():
    plan = build_plan(tasks=(task("T1"), task("T1")))

    with pytest.raises(PlanValidationError, match="Duplicate task IDs"):
        validate_plan(plan)


def test_unknown_dependency_is_rejected():
    plan = build_plan(tasks=(task("T1"), task("T2", deps=("GHOST",))))

    with pytest.raises(PlanValidationError, match="Unknown dependencies"):
        validate_plan(plan)


def test_cycle_is_rejected():
    plan = build_plan(
        tasks=(
            task("T1", deps=("T2",)),
            task("T2", deps=("T1",)),
        )
    )

    with pytest.raises(DependencyCycleError):
        validate_plan(plan)


def test_plan_must_include_requirements():
    with pytest.raises(PlanValidationError, match="requirements"):
        validate_plan(build_plan(requirement_ids=()))


def test_plan_must_map_acceptance_criteria():
    plan = build_plan(
        tasks=(task("T1", acs=()),),
    )

    with pytest.raises(PlanValidationError, match="acceptance criteria"):
        validate_plan(plan)


def test_referenced_criterion_must_exist():
    # the plan references AC-001, but only AC-999 is defined
    other = AcceptanceCriterion(
        id="AC-999",
        given="Something",
        when="Happens",
        then="It works",
        verification_method="manual review",
    )

    with pytest.raises(PlanValidationError, match="unknown acceptance criterion"):
        validate_plan(build_plan(), criteria=(other,))


def test_security_critical_criterion_must_be_covered():
    normal = criteria()[0]
    security = AcceptanceCriterion(
        id="AC-SEC-001",
        given="An employee",
        when="They try to approve their own expense",
        then="The request is refused",
        verification_method="authorization test",
        security_critical=True,
    )
    plan = build_plan(tasks=(task("T1", acs=("AC-001",)),))

    with pytest.raises(PlanValidationError, match="security-critical"):
        validate_plan(plan, criteria=(normal, security))


def test_plan_over_the_time_budget_is_rejected():
    # 4 tasks x 40h = 160h against max_duration_days=2 -> 16h at 8h/day
    plan = build_plan(
        tasks=(
            task("T1", hours=40),
            task("T2", deps=("T1",), hours=40),
            task("T3", deps=("T2",), hours=40),
            task("T4", deps=("T3",), hours=40),
        ),
        max_duration_days=2.0,
    )

    with pytest.raises(PlanValidationError, match="time budget"):
        validate_plan(plan)
