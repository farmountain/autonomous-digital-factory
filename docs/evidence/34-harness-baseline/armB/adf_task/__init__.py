"""ADF agent-workflow task state machine.

Public API::

    TaskStatus, Task, Evidence, EvidenceResult, EvidenceType,
    transition_task, can_retry
"""

from __future__ import annotations

from .errors import (
    InvalidTransitionError,
    MissingEvidenceError,
    MissingFailureReasonError,
    TaskError,
)
from .models import (
    Evidence,
    EvidenceResult,
    EvidenceType,
    Task,
    TaskStatus,
)
from .state_machine import (
    ALLOWED_TRANSITIONS,
    MAX_RETRIES,
    can_retry,
    transition_task,
)

__all__ = [
    "ALLOWED_TRANSITIONS",
    "MAX_RETRIES",
    "Evidence",
    "EvidenceResult",
    "EvidenceType",
    "InvalidTransitionError",
    "MissingEvidenceError",
    "MissingFailureReasonError",
    "Task",
    "TaskError",
    "TaskStatus",
    "can_retry",
    "transition_task",
]
