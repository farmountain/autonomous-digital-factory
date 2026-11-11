"""Controlled-improvement state machine (W6-S6).

Production deployment is deliberately not a state: this session can reach an
approved candidate, never a deployed one.
"""

from __future__ import annotations

from enum import StrEnum


class State(StrEnum):
    OBSERVED = "OBSERVED"
    HYPOTHESIS_CREATED = "HYPOTHESIS_CREATED"
    CANDIDATE_CREATED = "CANDIDATE_CREATED"
    EXPERIMENT_READY = "EXPERIMENT_READY"
    EXPERIMENT_RUNNING = "EXPERIMENT_RUNNING"
    EXPERIMENT_COMPLETED = "EXPERIMENT_COMPLETED"
    EVALUATED = "EVALUATED"
    REGRESSION_PASSED = "REGRESSION_PASSED"
    REGRESSION_FAILED = "REGRESSION_FAILED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    HELD = "HELD"
    ABORTED = "ABORTED"


ALLOWED = {
    State.OBSERVED: {State.HYPOTHESIS_CREATED, State.ABORTED},
    State.HYPOTHESIS_CREATED: {State.CANDIDATE_CREATED, State.HELD, State.ABORTED},
    State.CANDIDATE_CREATED: {State.EXPERIMENT_READY, State.HELD, State.ABORTED},
    State.EXPERIMENT_READY: {State.EXPERIMENT_RUNNING, State.ABORTED},
    State.EXPERIMENT_RUNNING: {State.EXPERIMENT_COMPLETED, State.ABORTED},
    State.EXPERIMENT_COMPLETED: {State.EVALUATED, State.ABORTED},
    State.EVALUATED: {State.REGRESSION_PASSED, State.REGRESSION_FAILED},
    State.REGRESSION_PASSED: {State.AWAITING_APPROVAL, State.REJECTED},
    State.REGRESSION_FAILED: {State.REJECTED, State.HELD},
    State.AWAITING_APPROVAL: {State.APPROVED, State.REJECTED, State.HELD},
    State.APPROVED: set(),
    State.REJECTED: set(),
    State.HELD: {State.CANDIDATE_CREATED, State.ABORTED},
    State.ABORTED: set(),
}


class IllegalTransition(RuntimeError):
    pass


def advance(current: State, target: State) -> State:
    if target not in ALLOWED[current]:
        raise IllegalTransition(f"{current.value} -> {target.value} is not allowed")
    return target
