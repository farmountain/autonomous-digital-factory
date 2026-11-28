"""W7-D6 — cost attribution and per-tenant failure isolation."""

from __future__ import annotations

import pytest

from adf.tenants.operations import (
    BreakerOpen,
    FailureIsolator,
    UsageEvent,
    UsageLedger,
)


def event(
    event_id: str, tenant: str, *, project: str = "p1", estimated=0.5, reconciled=None
):
    return UsageEvent(
        event_id=event_id,
        tenant_id=tenant,
        project_id=project,
        workflow_id="wf-1",
        task_id="t-1",
        agent_id="agent-1",
        provider="deepseek",
        estimated_usd=estimated,
        reconciled_usd=reconciled,
    )


def test_duplicate_events_are_idempotent_and_not_double_counted():
    ledger = UsageLedger()
    assert ledger.add(event("e1", "tenant-a")) is True
    assert ledger.add(event("e1", "tenant-a")) is False
    assert ledger.totals("tenant-a")["events"] == 1
    assert ledger.totals("tenant-a")["estimated_usd"] == 0.5


def test_costs_are_attributed_by_tenant_and_project():
    ledger = UsageLedger()
    ledger.add(event("e1", "tenant-a", project="p1", estimated=1.0))
    ledger.add(event("e2", "tenant-a", project="p2", estimated=2.0))
    ledger.add(event("e3", "tenant-b", project="p1", estimated=4.0))
    assert ledger.totals("tenant-a")["estimated_usd"] == 3.0
    assert ledger.by_project("tenant-a") == {
        "p1": {"events": 1, "estimated_usd": 1.0},
        "p2": {"events": 1, "estimated_usd": 2.0},
    }
    assert set(ledger.by_tenant()) == {"tenant-a", "tenant-b"}


def test_estimated_and_reconciled_billing_are_never_conflated():
    ledger = UsageLedger()
    ledger.add(event("e1", "tenant-a", estimated=1.0))
    partial = ledger.totals("tenant-a")
    assert partial["estimated_usd"] == 1.0
    assert partial["reconciled_usd"] is None
    assert partial["reconciled"] is False
    ledger.add(event("e2", "tenant-a", estimated=1.0, reconciled=0.8))
    partial = ledger.totals("tenant-a")
    assert partial["reconciled"] is False
    assert partial["gap_usd"] is None  # one event is still unreconciled

    complete = UsageLedger()
    complete.add(event("e1", "tenant-a", estimated=1.0, reconciled=1.0))
    complete.add(event("e2", "tenant-a", estimated=1.0, reconciled=0.8))
    totals = complete.totals("tenant-a")
    assert totals["reconciled"] is True
    assert totals["gap_usd"] == pytest.approx(0.2)


def test_failure_isolation_opens_only_the_failing_tenant():
    isolator = FailureIsolator(threshold=2)
    for _ in range(2):
        isolator.record_failure("tenant-a")
    assert isolator.allow("tenant-a") is False
    assert isolator.allow("tenant-b") is True
    assert isolator.state() == {"tenant-a": "OPEN", "tenant-b": "CLOSED"}
    with pytest.raises(BreakerOpen, match="tenant-a"):
        isolator.require("tenant-a")
    isolator.record_success("tenant-a")
    assert isolator.allow("tenant-a") is True


def test_negative_negative_cost_and_missing_attribution_are_rejected():
    with pytest.raises(ValueError, match="missing"):
        event("e1", "")
    with pytest.raises(ValueError, match="cannot be negative"):
        event("e2", "tenant-a", estimated=-1.0)
