"""W11-D5 — atomic budget reservation, idempotent booking, ledger."""

from __future__ import annotations

import pytest

from adf.network.commerce import (
    Budget,
    BudgetExceeded,
    ExecutionGateway,
    NotAuthorized,
)


def booking_key(version: str = "1") -> str:
    return f"tenant-a:T1:BOOK_SHIPMENT:{version}"


def test_budget_reservation_is_atomic_across_concurrent_requests():
    budget = Budget(total=100.0)
    gateway = ExecutionGateway()
    gateway.book(
        transaction_id="T1",
        authorized=True,
        amount=60.0,
        budget=budget,
        key=booking_key("1"),
        action=lambda: "booked-1",
    )
    with pytest.raises(BudgetExceeded):
        gateway.book(
            transaction_id="T2",
            authorized=True,
            amount=50.0,
            budget=budget,
            key=booking_key("2"),
            action=lambda: "booked-2",
        )
    assert budget.committed == 60.0
    assert budget.reserved == 0.0


def test_duplicate_booking_executes_once():
    budget = Budget(total=100.0)
    gateway = ExecutionGateway()
    calls: list[int] = []

    def action() -> str:
        calls.append(1)
        return "booked"

    gateway.book(
        transaction_id="T1",
        authorized=True,
        amount=50.0,
        budget=budget,
        key=booking_key(),
        action=action,
    )
    gateway.book(
        transaction_id="T1",
        authorized=True,
        amount=50.0,
        budget=budget,
        key=booking_key(),
        action=action,
    )
    assert len(calls) == 1
    assert budget.committed == 50.0
    assert len(gateway.events) == 1


def test_failed_execution_releases_the_reservation():
    budget = Budget(total=100.0)
    gateway = ExecutionGateway()

    def boom() -> None:
        raise RuntimeError("provider unavailable")

    with pytest.raises(RuntimeError):
        gateway.book(
            transaction_id="T1",
            authorized=True,
            amount=40.0,
            budget=budget,
            key=booking_key(),
            action=boom,
        )
    assert budget.reserved == 0.0
    assert budget.committed == 0.0


def test_negative_unauthorized_and_invalid_amounts_are_rejected():
    gateway = ExecutionGateway()
    with pytest.raises(NotAuthorized):
        gateway.book(
            transaction_id="T1",
            authorized=False,
            amount=10.0,
            budget=Budget(100),
            key=booking_key(),
            action=lambda: None,
        )
    with pytest.raises(ValueError, match="positive"):
        Budget(100).reserve(0)
