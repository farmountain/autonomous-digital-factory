"""W10-D6 — saga compensation, outbox, unknown-outcome reconciliation."""

from __future__ import annotations

from adf.business.saga import (
    Outbox,
    OutboxEvent,
    PostingOutcome,
    SagaStatus,
    SagaStep,
    execute_saga,
    reconcile_posting,
)


def test_saga_compensates_completed_steps_in_reverse_order():
    calls: list[str] = []

    def step(name: str, fail: bool = False) -> SagaStep:
        def forward() -> None:
            calls.append(f"do:{name}")
            if fail:
                raise RuntimeError(f"{name} failed")

        return SagaStep(name, forward, lambda: calls.append(f"undo:{name}"))

    result = execute_saga([step("a"), step("b"), step("c", fail=True)])
    assert result.status is SagaStatus.COMPENSATED
    assert result.completed == ("a", "b")
    assert calls == ["do:a", "do:b", "do:c", "undo:b", "undo:a"]


def test_negative_failed_compensation_escalates_to_manual():
    def bad_compensation() -> None:
        raise RuntimeError("cannot reverse")

    def fail() -> None:
        raise RuntimeError("forward failed")

    result = execute_saga(
        [
            SagaStep("a", lambda: None, bad_compensation),
            SagaStep("b", fail, lambda: None),
        ]
    )
    assert result.status is SagaStatus.COMPENSATION_REQUIRED
    assert result.compensation_failures == ("a: cannot reverse",)


def test_outbox_publishes_each_event_once():
    outbox = Outbox()
    assert outbox.enqueue(OutboxEvent("e1", "tx-1", "INVOICE_POSTED", {})) is True
    assert outbox.enqueue(OutboxEvent("e1", "tx-1", "INVOICE_POSTED", {})) is False
    published: list[str] = []
    assert outbox.publish(lambda event: published.append(event.event_id)) == 1
    assert outbox.publish(lambda event: published.append(event.event_id)) == 0
    assert published == ["e1"]


def test_unknown_outcome_is_reconciled_not_assumed():
    assert reconcile_posting(lambda ref: True, "INV-1") is PostingOutcome.POSTED
    assert reconcile_posting(lambda ref: False, "INV-1") is PostingOutcome.NOT_POSTED
    assert reconcile_posting(lambda ref: None, "INV-1") is PostingOutcome.INCONCLUSIVE


def test_negative_saga_stops_at_first_failure():
    calls: list[str] = []

    def forward(name: str):
        def inner() -> None:
            calls.append(name)
            if name == "b":
                raise RuntimeError("b")

        return inner

    execute_saga(
        [
            SagaStep("a", forward("a"), lambda: None),
            SagaStep("b", forward("b"), lambda: None),
            SagaStep("c", forward("c"), lambda: None),
        ]
    )
    assert calls == ["a", "b"]


def test_negative_no_duplicate_outbox_enqueue_and_publish_once():
    outbox = Outbox()
    outbox.enqueue(OutboxEvent("e1", "tx", "TYPE", {}))
    assert outbox.enqueue(OutboxEvent("e1", "tx", "TYPE", {})) is False
    assert len(outbox.events) == 1
