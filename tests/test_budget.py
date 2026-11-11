"""Budget accounting: boundaries, concurrency, restart (Week 5 Day 4)."""

import threading

import pytest

from adf.governance.budget import BudgetExceeded, BudgetLedger, BudgetScope


def scope(kind="workflow", key="R1"):
    return BudgetScope(kind, key)


def test_reservation_within_limit_succeeds(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.db")
    ledger.set_limit(scope(), 10.0)

    assert ledger.reserve(scope(), 4.0) is True
    assert ledger.remaining(scope()) == pytest.approx(6.0)
    assert ledger.spent(scope()) == pytest.approx(4.0)


def test_reservation_beyond_limit_is_refused_without_charging(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.db")
    ledger.set_limit(scope(), 5.0)
    ledger.reserve(scope(), 4.0)

    assert ledger.reserve(scope(), 2.0) is False
    assert ledger.spent(scope()) == pytest.approx(4.0)


def test_exact_limit_is_allowed(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.db")
    ledger.set_limit(scope(), 5.0)

    assert ledger.reserve(scope(), 5.0) is True
    assert ledger.remaining(scope()) == pytest.approx(0.0)


def test_release_returns_an_unused_reservation(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.db")
    ledger.set_limit(scope(), 10.0)
    ledger.reserve(scope(), 3.0)

    ledger.release(scope(), 3.0)

    assert ledger.spent(scope()) == pytest.approx(0.0)


def test_release_never_goes_negative(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.db")
    ledger.set_limit(scope(), 10.0)

    ledger.release(scope(), 2.0)

    assert ledger.spent(scope()) == pytest.approx(0.0)


def test_budget_survives_restart(tmp_path):
    path = tmp_path / "durable.db"
    first = BudgetLedger(path)
    first.set_limit(scope(), 10.0)
    first.reserve(scope(), 7.0)
    first.close()

    second = BudgetLedger(path)

    assert second.spent(scope()) == pytest.approx(7.0)
    assert second.reserve(scope(), 4.0) is False


def test_unknown_scope_raises_rather_than_defaulting(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.db")

    with pytest.raises(KeyError):
        ledger.reserve(scope(), 1.0)
    with pytest.raises(KeyError):
        ledger.remaining(scope())


def test_concurrent_reservations_cannot_overspend(tmp_path):
    path = tmp_path / "concurrent.db"
    ledger = BudgetLedger(path)
    ledger.set_limit(scope("workflow", "concurrent"), 100.0)

    successes: list[bool] = []
    lock = threading.Lock()

    def worker():
        local = BudgetLedger(path)
        granted = local.reserve(scope("workflow", "concurrent"), 10.0)
        with lock:
            successes.append(granted)
        local.close()

    threads = [threading.Thread(target=worker) for _ in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert successes.count(True) == 10
    assert ledger.spent(scope("workflow", "concurrent")) == pytest.approx(100.0)


def test_negative_amounts_and_limits_are_rejected(tmp_path):
    ledger = BudgetLedger(tmp_path / "budget.db")

    with pytest.raises(ValueError):
        ledger.set_limit(scope(), -1)
    ledger.set_limit(scope(), 1.0)
    with pytest.raises(ValueError):
        ledger.reserve(scope(), -1)


@pytest.mark.parametrize("kind", ["workflow", "task", "agent", "tool"])
def test_all_four_scope_levels_exist(kind):
    assert scope(kind).id == f"{kind}:R1"


def test_unknown_scope_kind_is_rejected():
    with pytest.raises(ValueError, match="unknown budget scope"):
        BudgetScope("planet", "x")


def test_budget_exceeded_is_available_for_callers_that_prefer_exceptions():
    assert issubclass(BudgetExceeded, RuntimeError)


def test_scope_requires_a_key():
    with pytest.raises(ValueError, match="requires a key"):
        BudgetScope("workflow", "")


def test_spent_on_unknown_scope_raises(tmp_path):
    with pytest.raises(KeyError):
        BudgetLedger(tmp_path / "b.db").spent(scope())


def test_release_rejects_a_negative_amount(tmp_path):
    ledger = BudgetLedger(tmp_path / "b.db")
    ledger.set_limit(scope(), 1.0)

    with pytest.raises(ValueError, match="non-negative"):
        ledger.release(scope(), -1)


def test_a_failure_mid_transaction_rolls_back_the_reservation(tmp_path):
    ledger = BudgetLedger(tmp_path / "b.db")
    ledger.set_limit(scope(), 10.0)

    real_cursor = ledger._cursor

    class FailingCursor:
        def __init__(self, inner):
            self.inner = inner

        def execute(self, sql, *params):
            if sql.startswith("UPDATE budgets SET spent = spent +"):
                raise RuntimeError("disk full")
            return self.inner.execute(sql, *params)

        def __getattr__(self, name):
            return getattr(self.inner, name)

    ledger._cursor = lambda: FailingCursor(real_cursor())

    with pytest.raises(RuntimeError, match="disk full"):
        ledger.reserve(scope(), 5.0)

    ledger._cursor = real_cursor
    assert ledger.spent(scope()) == pytest.approx(0.0)


def test_rollback_failure_does_not_mask_the_original_error(tmp_path):
    import sqlite3

    ledger = BudgetLedger(tmp_path / "b.db")
    ledger.set_limit(scope(), 10.0)
    real_cursor = ledger._cursor

    class RollbackFails:
        def __init__(self, inner):
            self.inner = inner

        def execute(self, sql, *params):
            if sql.startswith("UPDATE budgets SET spent = spent +"):
                raise RuntimeError("disk full")
            if sql == "ROLLBACK":
                raise sqlite3.OperationalError("no transaction")
            return self.inner.execute(sql, *params)

        def __getattr__(self, name):
            return getattr(self.inner, name)

    ledger._cursor = lambda: RollbackFails(real_cursor())

    with pytest.raises(RuntimeError, match="disk full"):
        ledger.reserve(scope(), 5.0)
