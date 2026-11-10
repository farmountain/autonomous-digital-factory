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


def test_constructed_accepted_task_is_rejected():

    with pytest.raises(ValidationError, match="ACCEPTED"):
        Task(
            title="Bypass attempt",
            status=TaskStatus.ACCEPTED,
        )


def test_constructed_verifying_task_is_still_allowed():

    task = Task(
        title="Build an API",
        status=TaskStatus.VERIFYING,
    )

    assert task.status == TaskStatus.VERIFYING


def test_rehydrate_loads_accepted_task():

    restored = Task.rehydrate(
        {"title": "Build an API", "status": "ACCEPTED"},
    )

    assert restored.status == TaskStatus.ACCEPTED
    assert restored.title == "Build an API"


def test_rehydrate_preserves_identity_and_fields():

    original = Task(
        title="Build an API",
        description="Build expense management API",
        priority=TaskPriority.HIGH,
    )

    restored = Task.rehydrate(original.model_dump(mode="json"))

    assert restored == original


def test_rehydrate_rejects_short_title():

    with pytest.raises(ValidationError):
        Task.rehydrate({"title": "x", "status": "ACCEPTED"})


def test_rehydrate_rejects_unknown_field():

    with pytest.raises(ValidationError):
        Task.rehydrate(
            {
                "title": "Build an API",
                "status": "ACCEPTED",
                "unexpected": "value",
            },
        )


def test_rehydrate_rejects_unknown_status():

    with pytest.raises(ValueError):
        Task.rehydrate({"title": "Build an API", "status": "NOT_A_STATUS"})


def test_acceptance_bypass_via_revalidation_is_rejected():
    """Dumping an accepted task and validating it again must not reopen the gap."""

    from adf.core.state_machine import transition_task
    from adf.models.evidence import Evidence, EvidenceResult, EvidenceType

    verifying = Task(title="Create expense API", status=TaskStatus.VERIFYING)
    evidence = Evidence(
        subject_id=verifying.id,
        evidence_type=EvidenceType.UNIT_TEST,
        result=EvidenceResult.PASS,
        executor="pytest",
    )
    accepted = transition_task(verifying, TaskStatus.ACCEPTED, evidence=[evidence])

    with pytest.raises(ValidationError, match="ACCEPTED"):
        Task.model_validate(accepted.model_dump())


def test_accepted_task_rehydrates_from_persisted_json():
    from adf.core.state_machine import transition_task
    from adf.models.evidence import Evidence, EvidenceResult, EvidenceType

    verifying = Task(
        title="Create expense API",
        status=TaskStatus.VERIFYING,
        acceptance_criteria=("Employee can submit expense",),
    )
    evidence = Evidence(
        subject_id=verifying.id,
        evidence_type=EvidenceType.UNIT_TEST,
        result=EvidenceResult.PASS,
        executor="pytest",
    )
    accepted = transition_task(verifying, TaskStatus.ACCEPTED, evidence=[evidence])

    restored = Task.rehydrate(accepted.model_dump_json())

    assert restored == accepted
    assert restored.status is TaskStatus.ACCEPTED


def test_rehydrate_rejects_invalid_uuid():
    payload = {"id": "not-a-uuid", "title": "Build an API", "status": "ACCEPTED"}

    with pytest.raises(ValidationError):
        Task.rehydrate(payload)
