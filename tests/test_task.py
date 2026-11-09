import pytest
from pydantic import ValidationError

from adf.models.task import Task, TaskPriority, TaskStatus


def test_create_task():

    task = Task(
        title="Create expense API",
        description="Build expense management API",
    )

    assert task.status == TaskStatus.CREATED
    assert task.title == "Create expense API"
    assert task.priority == TaskPriority.MEDIUM


def test_task_requires_valid_title():

    with pytest.raises(ValidationError):
        Task(
            title="",
        )


def test_task_rejects_overlong_title():

    with pytest.raises(ValidationError):
        Task(
            title="x" * 201,
        )


def test_task_cannot_be_mutated():

    task = Task(
        title="Create expense API",
    )

    with pytest.raises(ValidationError):
        task.status = TaskStatus.ACCEPTED


def test_task_rejects_unknown_fields():

    with pytest.raises(ValidationError):
        Task(
            title="Create expense API",
            unexpected="value",
        )


def test_task_rejects_unknown_status():

    with pytest.raises(ValidationError):
        Task(
            title="Create expense API",
            status="NOT_A_STATUS",
        )


def test_each_task_has_a_unique_identity():

    first = Task(title="Create expense API")
    second = Task(title="Create expense API")

    assert first.id != second.id


def test_task_defaults_for_optional_collections():

    task = Task(title="Create expense API")

    assert task.acceptance_criteria == ()
    assert task.dependency_ids == ()


def test_task_round_trips_through_json():

    task = Task(
        title="Create expense API",
        acceptance_criteria=("Employee can submit expense",),
    )

    restored = Task.model_validate_json(task.model_dump_json())

    assert restored == task


def test_ci_negative_probe():
    assert 1 == 2
