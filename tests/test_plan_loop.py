import pytest

from adf.planning.loop import PlanningBudget, run_planning_loop


def test_first_valid_plan_finishes_immediately():
    result = run_planning_loop(
        generate_plan=lambda attempt: f"plan-{attempt}",
        validate_plan=lambda plan: None,
        budget=PlanningBudget(max_iterations=3),
    )

    assert result.status == "READY"
    assert result.iterations == 1
    assert result.plan == "plan-1"


def test_plan_accepted_on_a_later_attempt():
    def validate(plan: str) -> None:
        if plan != "plan-3":
            raise ValueError("not ready")

    result = run_planning_loop(
        generate_plan=lambda attempt: f"plan-{attempt}",
        validate_plan=validate,
        budget=PlanningBudget(max_iterations=3),
    )

    assert result.status == "READY"
    assert result.iterations == 3


def test_exhausted_budget_requires_human_review():
    def validate(plan: str) -> None:
        raise ValueError("still broken")

    result = run_planning_loop(
        generate_plan=lambda attempt: "plan",
        validate_plan=validate,
        budget=PlanningBudget(max_iterations=2),
    )

    assert result.status == "REQUIRES_HUMAN_REVIEW"
    assert result.iterations == 2
    assert result.plan is None
    assert "still broken" in result.reason


def test_budget_must_allow_at_least_one_iteration():
    with pytest.raises(ValueError, match="max_iterations"):
        PlanningBudget(max_iterations=0)


def test_generator_errors_are_not_swallowed():
    def boom(attempt: int) -> str:
        raise RuntimeError("model timeout")

    with pytest.raises(RuntimeError):
        run_planning_loop(
            generate_plan=boom,
            validate_plan=lambda plan: None,
            budget=PlanningBudget(max_iterations=2),
        )
