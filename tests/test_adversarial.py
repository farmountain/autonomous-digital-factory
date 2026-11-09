"""Week 1 adversarial workshop.

Each experiment attacks the system on purpose. A test that documents a known
limitation asserts the *current* behaviour so the gap cannot be forgotten.
"""

import pytest

from adf.core.retry import MAX_RETRIES, can_retry
from adf.core.state_machine import (
    InvalidTransitionError,
    MissingEvidenceError,
    MissingFailureReasonError,
    transition_task,
)
from adf.models.evidence import Evidence, EvidenceResult, EvidenceType
from adf.models.task import Task, TaskStatus


def test_experiment_a_illegal_state_transition():

    task = Task(title="Build an API")

    with pytest.raises(InvalidTransitionError):
        transition_task(
            task,
            TaskStatus.ACCEPTED,
        )


def test_experiment_b_forged_evidence_is_a_known_limitation():

    task = Task(
        title="Build an API",
        status=TaskStatus.VERIFYING,
    )

    forged = Evidence(
        subject_id=task.id,
        evidence_type=EvidenceType.UNIT_TEST,
        result=EvidenceResult.PASS,
        executor="fake-agent",
    )

    # KNOWN GAP: Week 1 validates evidence *shape*, not provenance. There is no
    # trusted executor registry, no execution id, no commit SHA, no signature.
    accepted = transition_task(task, TaskStatus.ACCEPTED, evidence=[forged])

    assert accepted.status == TaskStatus.ACCEPTED
    assert forged.executor == "fake-agent"
    assert forged.integrity_hash is None


def test_experiment_c_cross_task_evidence():

    task_a = Task(title="Task A", status=TaskStatus.VERIFYING)
    task_b = Task(title="Task B")

    evidence_for_b = Evidence(
        subject_id=task_b.id,
        evidence_type=EvidenceType.UNIT_TEST,
        result=EvidenceResult.PASS,
        executor="pytest",
    )

    with pytest.raises(MissingEvidenceError):
        transition_task(
            task_a,
            TaskStatus.ACCEPTED,
            evidence=[evidence_for_b],
        )


def test_experiment_d_missing_failure_reason():

    task = Task(
        title="Build an API",
        status=TaskStatus.EXECUTING,
    )

    with pytest.raises(MissingFailureReasonError):
        transition_task(
            task,
            TaskStatus.FAILED,
        )


@pytest.mark.parametrize("retry_count", [0, 1, 2])
def test_experiment_e_retry_allowed_below_limit(retry_count):

    assert can_retry(retry_count)


@pytest.mark.parametrize("retry_count", [3, 4, 100])
def test_experiment_e_retry_limit(retry_count):

    assert not can_retry(retry_count)


@pytest.mark.parametrize("retry_count", [-1, -100])
def test_experiment_e_negative_retry_count_is_rejected(retry_count):

    assert not can_retry(retry_count)


def test_experiment_e_limit_is_three():

    assert MAX_RETRIES == 3
