"""Saga compensation, outbox and unknown-outcome reconciliation (W10-D6).

Compensation runs in reverse order and is itself recorded; a failed compensation
escalates to manual handling. A posting whose outcome is unknown is reconciled
by re-querying the external reference, never by blind retry.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum


class SagaStatus(StrEnum):
    COMPLETED = "COMPLETED"
    COMPENSATED = "COMPENSATED"
    COMPENSATION_REQUIRED = "COMPENSATION_REQUIRED"


@dataclass(frozen=True)
class SagaStep:
    name: str
    forward: Callable[[], None]
    compensate: Callable[[], None]


@dataclass(frozen=True)
class SagaResult:
    status: SagaStatus
    completed: tuple[str, ...]
    compensation_failures: tuple[str, ...] = ()
    original_error: str = ""


def execute_saga(steps: list[SagaStep]) -> SagaResult:
    completed: list[SagaStep] = []
    for step in steps:
        try:
            step.forward()
            completed.append(step)
        except Exception as error:  # noqa: BLE001 - recorded, then compensated
            failures: list[str] = []
            for done in reversed(completed):
                try:
                    done.compensate()
                except Exception as compensation_error:  # noqa: BLE001
                    failures.append(f"{done.name}: {compensation_error}")
            status = (
                SagaStatus.COMPENSATION_REQUIRED
                if failures
                else SagaStatus.COMPENSATED
            )
            return SagaResult(
                status,
                tuple(step.name for step in completed),
                tuple(failures),
                str(error),
            )
    return SagaResult(SagaStatus.COMPLETED, tuple(step.name for step in steps))


@dataclass(frozen=True)
class OutboxEvent:
    event_id: str
    transaction_id: str
    event_type: str
    payload: dict
    published: bool = False


@dataclass
class Outbox:
    events: dict[str, OutboxEvent] = field(default_factory=dict)

    def enqueue(self, event: OutboxEvent) -> bool:
        if event.event_id in self.events:
            return False
        self.events[event.event_id] = event
        return True

    def publish(self, publisher: Callable[[OutboxEvent], None]) -> int:
        count = 0
        for event_id, event in list(self.events.items()):
            if event.published:
                continue
            publisher(event)
            self.events[event_id] = OutboxEvent(
                event.event_id,
                event.transaction_id,
                event.event_type,
                event.payload,
                True,
            )
            count += 1
        return count


class PostingOutcome(StrEnum):
    POSTED = "POSTED"
    NOT_POSTED = "NOT_POSTED"
    INCONCLUSIVE = "INCONCLUSIVE"


def reconcile_posting(
    query: Callable[[str], bool | None], reference: str
) -> PostingOutcome:
    result = query(reference)
    if result is True:
        return PostingOutcome.POSTED
    if result is False:
        return PostingOutcome.NOT_POSTED
    return PostingOutcome.INCONCLUSIVE
