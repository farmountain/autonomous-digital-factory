"""Commerce execution gateway with atomic budget and idempotency (W11-D5).

The gateway is the only path to an external booking. It checks authorization,
reserves budget atomically, executes once per idempotency key, and releases the
reservation if execution fails.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field


class BudgetExceeded(RuntimeError):
    pass


class NotAuthorized(PermissionError):
    pass


@dataclass
class Budget:
    total: float
    committed: float = 0.0
    reserved: float = 0.0

    def __post_init__(self) -> None:
        if self.total < 0:
            raise ValueError("budget cannot be negative")

    @property
    def available(self) -> float:
        return self.total - self.committed - self.reserved

    def reserve(self, amount: float) -> None:
        if amount <= 0:
            raise ValueError("reservation must be positive")
        if amount > self.available + 1e-9:
            raise BudgetExceeded(f"requested {amount}, available {self.available}")
        self.reserved += amount

    def commit(self, amount: float) -> None:
        if amount <= 0 or amount > self.reserved + 1e-9:
            raise ValueError("commit must match a reservation")
        self.reserved -= amount
        self.committed += amount

    def release(self, amount: float) -> None:
        self.reserved = max(0.0, self.reserved - amount)


@dataclass(frozen=True)
class LedgerEvent:
    event_type: str
    transaction_id: str
    amount: float
    reference: str


@dataclass
class ExecutionGateway:
    events: list[LedgerEvent] = field(default_factory=list)
    _results: dict[str, object] = field(default_factory=dict)

    def execute_once(
        self, key: str, action: Callable[[], object]
    ) -> tuple[object, bool]:
        if key in self._results:
            return self._results[key], False
        result = action()
        self._results[key] = result
        return result, True

    def book(
        self,
        *,
        transaction_id: str,
        authorized: bool,
        amount: float,
        budget: Budget,
        key: str,
        action: Callable[[], object],
    ) -> object:
        if not authorized:
            raise NotAuthorized("transaction is not authorized")
        if key in self._results:
            return self._results[key]
        budget.reserve(amount)
        try:
            result, created = self.execute_once(key, action)
        except Exception:
            budget.release(amount)
            raise
        if created:
            budget.commit(amount)
            self.events.append(
                LedgerEvent("BOOKING_CONFIRMED", transaction_id, amount, key)
            )
        else:
            budget.release(amount)
        return result
