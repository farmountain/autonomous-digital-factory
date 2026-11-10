"""Exceptions raised by the ADF task state machine."""

from __future__ import annotations


class TaskError(Exception):
    """Base class for all task workflow errors."""


class InvalidTransitionError(TaskError):
    """Raised when a transition is not part of the closed whitelist."""


class MissingEvidenceError(TaskError):
    """Raised when accepting a task without passing evidence for that task."""


class MissingFailureReasonError(TaskError):
    """Raised when failing a task without a non-blank failure reason."""
