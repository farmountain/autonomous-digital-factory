import pytest
from pydantic import ValidationError

from adf.planning.models import TaskPlan, can_allocate


def test_task_plan_defaults():
    plan = TaskPlan(task_id="T4", estimated_hours=4, risk_score=0.3)

    assert plan.required_capabilities == ()
    assert plan.required_resources == {}
    assert plan.risk_score == 0.3


def test_task_plan_rejects_non_positive_hours():
    with pytest.raises(ValidationError):
        TaskPlan(task_id="T4", estimated_hours=0, risk_score=0.1)


def test_task_plan_rejects_risk_outside_unit_interval():
    with pytest.raises(ValidationError):
        TaskPlan(task_id="T4", estimated_hours=4, risk_score=1.5)


def test_task_plan_is_frozen_and_closed():
    plan = TaskPlan(task_id="T4", estimated_hours=4, risk_score=0.3)

    with pytest.raises(ValidationError):
        plan.task_id = "T5"

    with pytest.raises(ValidationError):
        TaskPlan(task_id="T4", estimated_hours=4, risk_score=0.3, owner="x")


def test_resource_capacity():
    capacity = {"developer": 1, "container": 2}

    assert can_allocate({"developer": 1, "container": 1}, capacity)
    assert not can_allocate({"developer": 2}, capacity)


def test_can_allocate_rejects_negative_requirement():
    assert not can_allocate({"developer": -1}, {"developer": 2})


def test_can_allocate_treats_unknown_resource_as_zero_capacity():
    assert not can_allocate({"gpu": 1}, {"developer": 1})
