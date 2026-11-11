"""Control-plane state (Week 4 W4.2).

The run state is a TypedDict so LangGraph can checkpoint it, but every record
inside it is a frozen Pydantic model: checkpoints may be reloaded, never
silently corrected.

ACCEPTED, AUTHORIZED and EXECUTED are distinct phases on purpose.
"""

from __future__ import annotations

import operator
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, TypedDict

from pydantic import BaseModel, ConfigDict, Field


class Phase(StrEnum):
    PLANNING = "PLANNING"
    VERIFYING = "VERIFYING"
    VERIFIED = "VERIFIED"
    AWAITING_AUTHORIZATION = "AWAITING_AUTHORIZATION"
    AUTHORIZED = "AUTHORIZED"
    EXECUTING = "EXECUTING"
    DONE = "DONE"
    REJECTED = "REJECTED"
    REFUSED = "REFUSED"
    FAILED = "FAILED"


TERMINAL_PHASES = frozenset({Phase.DONE, Phase.REJECTED, Phase.REFUSED, Phase.FAILED})


class Transition(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    seq: int
    node: str
    phase: str
    detail: str = ""
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class Approval(BaseModel):
    """Human authorization, bound to one plan digest and one run."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    approval_id: str
    run_id: str
    plan_digest: str
    approver: str
    approved_at: str
    expires_at: str
    note: str = ""

    def is_valid_at(self, now: datetime) -> bool:
        return datetime.fromisoformat(self.expires_at) > now


class Attempt(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    attempt: int
    plan_digest: str | None = None
    issue_codes: tuple[str, ...] = ()
    scope_codes: tuple[str, ...] = ()
    introduced_codes: tuple[str, ...] = ()
    accepted: bool = False
    error_code: str | None = None
    provider: str | None = None
    model: str | None = None
    prompt_digest: str | None = None
    cost_usd: float | None = None
    latency_s: float | None = None
    raw_response: str | None = None


class TaskResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str
    idempotency_key: str
    status: str
    detail: str = ""
    created: bool = True
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class RunState(TypedDict, total=False):
    run_id: str
    spec_digest: str
    goal: str

    plan: dict | None
    plan_digest: str | None
    issues: list[dict]
    previous_issues: list[dict]
    attempts: list[dict]

    phase: str
    approval: dict | None
    authorized: bool
    authorization: dict | None

    results: Annotated[list[dict], operator.add]
    transitions: Annotated[list[dict], operator.add]

    error: str | None
    retries: int
    max_retries: int
    introduced: list[str]
    baseline_criteria: list[str]
    verification: dict | None
    recovery: Annotated[list[dict], operator.add]


def initial_state(
    run_id: str,
    spec_digest: str,
    goal: str,
    max_retries: int = 2,
    approval: Approval | None = None,
) -> RunState:
    return {
        "run_id": run_id,
        "spec_digest": spec_digest,
        "goal": goal,
        "plan": None,
        "plan_digest": None,
        "issues": [],
        "previous_issues": [],
        "attempts": [],
        "phase": Phase.PLANNING.value,
        "approval": approval.model_dump(mode="json") if approval else None,
        "authorized": False,
        "authorization": None,
        "results": [],
        "transitions": [],
        "error": None,
        "retries": 0,
        "max_retries": max_retries,
        "introduced": [],
    }
