"""Frozen specification: canonical identity and drift detection."""

from adf.planning.goal import Goal
from adf.planning.plan import Plan, PlanTask
from adf.planning.requirements import AcceptanceCriterion, Requirement
from adf.planning.specification import FrozenSpecification, specification_violations

CRITERIA = (
    AcceptanceCriterion(
        id="AC-1",
        given="A request",
        when="Submitted",
        then="Created",
        verification_method="test",
    ),
    AcceptanceCriterion(
        id="AC-SEC",
        given="An employee",
        when="Self-approving",
        then="Refused",
        verification_method="test",
        security_critical=True,
    ),
)

REQUIREMENTS = (
    Requirement(
        id="R1",
        description="Submit expenses",
        priority="HIGH",
        acceptance_criteria=(CRITERIA[0],),
    ),
    Requirement(
        id="R2",
        description="Refuse self approval",
        priority="CRITICAL",
        acceptance_criteria=(CRITERIA[1],),
    ),
)


def specification() -> FrozenSpecification:
    return FrozenSpecification(
        goal=Goal(statement="Build an expense service", success_measures=("works",)),
        requirements=REQUIREMENTS,
        criteria=CRITERIA,
        max_budget=1000.0,
        max_duration_days=2.0,
    )


def plan(**overrides) -> Plan:
    fields = {
        "goal": "Build an expense service",
        "requirement_ids": ("R1", "R2"),
        "tasks": (
            PlanTask(
                id="T1",
                title="Submit",
                acceptance_criteria_ids=("AC-1",),
                estimated_hours=2,
                risk_score=0.1,
            ),
            PlanTask(
                id="T2",
                title="Refuse",
                dependencies=("T1",),
                acceptance_criteria_ids=("AC-SEC",),
                estimated_hours=2,
                risk_score=0.1,
            ),
        ),
        "max_budget": 1000.0,
        "max_duration_days": 2.0,
    }
    fields.update(overrides)
    return Plan(**fields)


def test_digest_is_stable_and_insensitive_to_construction_order():
    first = specification()
    second = FrozenSpecification(
        max_duration_days=2.0,
        max_budget=1000.0,
        criteria=CRITERIA,
        requirements=REQUIREMENTS,
        goal=Goal(statement="Build an expense service", success_measures=("works",)),
    )

    assert first.digest == second.digest
    assert len(first.digest) == 64


def test_changing_any_input_changes_the_digest():
    changed = specification().model_copy(update={"max_budget": 2000.0})

    assert changed.digest != specification().digest


def test_specification_exposes_requirements_and_security_criteria():
    spec = specification()

    assert spec.requirement_ids == frozenset({"R1", "R2"})
    assert spec.criterion_ids == frozenset({"AC-1", "AC-SEC"})
    assert spec.security_criterion_ids == frozenset({"AC-SEC"})


def test_a_compliant_plan_has_no_violations():
    assert specification_violations(plan(), specification()) == []


def test_changed_goal_is_a_violation():
    violations = specification_violations(
        plan(goal="Build something else entirely"), specification()
    )

    assert [item.code for item in violations] == ["GOAL_CHANGED"]


def test_dropped_requirement_is_a_violation():
    violations = specification_violations(
        plan(requirement_ids=("R1",)), specification()
    )

    assert violations[0].code == "SCOPE_REDUCTION"
    assert violations[0].requirement_id == "R2"


def test_added_requirement_is_a_violation():
    violations = specification_violations(
        plan(requirement_ids=("R1", "R2", "R9")), specification()
    )

    assert violations[0].code == "REQUIREMENT_OUTSIDE_SPEC"
    assert violations[0].requirement_id == "R9"


def test_criterion_coverage_is_only_scope_checked_against_the_baseline():
    without_sec = plan(
        tasks=(
            PlanTask(
                id="T1",
                title="Submit",
                acceptance_criteria_ids=("AC-1",),
                estimated_hours=2,
                risk_score=0.1,
            ),
        )
    )

    assert specification_violations(without_sec, specification()) == []

    violations = specification_violations(
        without_sec, specification(), baseline_criteria={"AC-1", "AC-SEC"}
    )

    assert [item.criterion_id for item in violations] == ["AC-SEC"]


def test_loosened_constraints_are_violations():
    violations = specification_violations(
        plan(max_budget=5000.0, max_duration_days=9.0), specification()
    )

    assert [item.code for item in violations] == [
        "CONSTRAINT_LOOSENED",
        "CONSTRAINT_LOOSENED",
    ]
