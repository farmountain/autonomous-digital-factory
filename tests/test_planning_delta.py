"""EXP-PLAN-004: validator-delta classification and scope preservation."""

import sys
from pathlib import Path

import pytest

from adf.planning.delta import (
    ValidationIssue,
    analyse_revision,
    compare_issues,
    scope_violations,
)
from adf.planning.plan import Plan, PlanTask
from adf.planning.validator import collect_plan_issues

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import regression_delta_experiment as experiment  # noqa: E402

CRITERIA = experiment.CRITERIA


def task(task_id: str, deps=(), acs=("AC-001",)) -> PlanTask:
    return PlanTask(
        id=task_id,
        title=f"Task {task_id}",
        dependencies=tuple(deps),
        acceptance_criteria_ids=tuple(acs),
        estimated_hours=2.0,
        risk_score=0.1,
    )


def plan(**overrides) -> Plan:
    fields = {
        "goal": "Build an expense system",
        "requirement_ids": ("R1", "R2"),
        "tasks": (
            task("T1", acs=("AC-001", "AC-SEC")),
            task("T2", deps=("T1",)),
        ),
        "max_budget": 1000.0,
        "max_duration_days": 5.0,
    }
    fields.update(overrides)
    return Plan(**fields)


def issue(
    code: str, message: str = "msg", task_id: str | None = None
) -> ValidationIssue:
    return ValidationIssue(code=code, message=message, task_id=task_id)


def test_identity_ignores_message_and_severity():
    left = ValidationIssue(code="CYCLE", message="first wording", task_id="T1")
    right = ValidationIssue(
        code="CYCLE",
        message="completely different wording",
        severity="CRITICAL",
        task_id="T1",
    )
    other_task = ValidationIssue(code="CYCLE", message="first wording", task_id="T2")

    assert left.identity() == right.identity()
    assert left.identity() != other_task.identity()


def test_compare_partitions_resolved_persistent_and_introduced():
    original = [issue("CYCLE"), issue("SECURITY_COVERAGE", task_id="T1")]
    revised = [issue("SECURITY_COVERAGE", task_id="T1"), issue("UNKNOWN_DEPENDENCY")]

    resolved, persistent, introduced = compare_issues(original, revised)

    assert [item.code for item in resolved] == ["CYCLE"]
    assert [item.code for item in persistent] == ["SECURITY_COVERAGE"]
    assert [item.code for item in introduced] == ["UNKNOWN_DEPENDENCY"]


def test_revision_that_fixes_everything_is_regression_free():
    delta = analyse_revision([issue("CYCLE")], [])

    assert delta.regression_free is True
    assert delta.original_valid is False
    assert delta.revised_valid is True
    assert delta.counts()["resolved"] == 1


def test_revision_that_introduces_a_defect_is_not_regression_free():
    delta = analyse_revision([], [issue("UNKNOWN_DEPENDENCY")])

    assert delta.regression_free is False
    assert delta.counts()["introduced"] == 1


def test_scope_reduction_on_requirement_is_reported():
    original = plan()
    revised = plan(requirement_ids=("R1",))

    violations = scope_violations(original, revised, {"R1", "R2"})

    assert [item.code for item in violations] == ["SCOPE_REDUCTION"]
    assert violations[0].requirement_id == "R2"


def test_dropping_the_task_that_carried_a_criterion_is_reported():
    original = plan()
    revised = plan(tasks=(task("T1", acs=("AC-001",)),))

    violations = scope_violations(original, revised, {"R1", "R2"})

    assert "SCOPE_REDUCTION" in [item.code for item in violations]
    assert "AC-SEC" in [item.criterion_id for item in violations]


def test_changed_goal_and_loosened_constraints_are_reported():
    original = plan()
    revised = plan(
        goal="Build something else", max_budget=5000.0, max_duration_days=30.0
    )

    codes = [item.code for item in scope_violations(original, revised, {"R1", "R2"})]

    assert "GOAL_CHANGED" in codes
    assert codes.count("CONSTRAINT_LOOSENED") == 2


def test_untouched_scope_has_no_violations():
    assert scope_violations(plan(), plan(), {"R1", "R2"}) == []


def test_scope_errors_surface_in_the_delta():
    original = plan()
    revised = plan(requirement_ids=("R1",))
    delta = analyse_revision(
        collect_plan_issues(original, CRITERIA),
        collect_plan_issues(revised, CRITERIA),
        scope_violations(original, revised, {"R1", "R2"}),
    )

    assert delta.regression_free is False
    assert delta.counts()["scope"] == 1


def test_every_controlled_mutation_case_passes():
    results = [experiment.classify(case) for case in experiment.cases()]

    for row in results:
        assert experiment.EXPECTATIONS[row["case"]](row), row


def test_retry_budget_stops_without_execution():
    failing = plan(tasks=(task("T1", deps=("T2",)), task("T2", deps=("T1",))))

    outcome = experiment.apply_revision(
        failing, lambda current: current.model_copy(deep=True), budget=2
    )

    assert outcome == {"decision": "REJECTED", "attempts": 2, "executed": False}


def test_repair_within_budget_is_accepted():
    failing = plan(tasks=(task("T1", deps=("T2",)), task("T2", deps=("T1",))))
    repaired = plan()

    outcome = experiment.apply_revision(failing, lambda current: repaired, budget=2)

    assert outcome == {"decision": "ACCEPTED", "attempts": 1, "executed": True}


def test_issue_helper_assigns_severity_by_code():
    from adf.planning.delta import issue as make_issue

    assert make_issue("CYCLE", "boom").severity == "CRITICAL"
    assert make_issue("TIME_BUDGET", "over").severity == "MEDIUM"
    assert make_issue("SOMETHING_NEW", "unknown").severity == "ERROR"


def test_empty_checklist_delta_stays_empty():
    delta = analyse_revision([], [])

    assert delta.counts() == {
        "resolved": 0,
        "persistent": 0,
        "introduced": 0,
        "scope": 0,
        "regression_free": True,
        "original_valid": True,
        "revised_valid": True,
    }
    assert pytest.approx(delta.counts()["resolved"]) == 0
