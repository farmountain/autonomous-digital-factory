"""W9-D4 — business event ledger, hash chain, idempotent connector."""

from __future__ import annotations

import pytest

from adf.outcomes.events import (
    BusinessEvent,
    BusinessEventLedger,
    ExternalConnector,
)


def event(event_id: str = "e1", **overrides) -> BusinessEvent:
    base = dict(
        event_id=event_id,
        tenant_id="tenant-a",
        event_type="invoice.posted",
        subject_id="invoice-1",
        occurred_at="2026-02-01T00:00:00+00:00",
        source="erp-connector",
        payload={"amount": 100},
        evidence_ref="erp:req-1",
    )
    base.update(overrides)
    return BusinessEvent(**base)


def test_append_chains_events_and_verifies():
    ledger = BusinessEventLedger()
    assert ledger.append(event("e1")) is True
    assert ledger.append(event("e2")) is True
    assert len(ledger) == 2
    assert ledger.verify() is True
    assert ledger.head != "0" * 64


def test_events_are_queryable_by_subject_and_tenant():
    ledger = BusinessEventLedger()
    ledger.append(event("e1"))
    ledger.append(event("e2", subject_id="invoice-2"))
    assert [item.event_id for item in ledger.by_subject("invoice-1")] == ["e1"]
    assert len(ledger.by_tenant("tenant-a")) == 2
    assert ledger.by_tenant("tenant-b") == ()


def test_negative_duplicate_event_is_idempotent_not_double_appended():
    ledger = BusinessEventLedger()
    ledger.append(event("e1"))
    assert ledger.append(event("e1")) is False
    assert len(ledger) == 1


def test_negative_tampering_breaks_the_chain():
    ledger = BusinessEventLedger()
    ledger.append(event("e1"))
    ledger.append(event("e2"))
    ledger._entries[0].event.payload["amount"] = 999  # simulated tamper
    assert ledger.verify() is False


def test_connector_requires_matching_source_and_is_idempotent():
    ledger = BusinessEventLedger()
    connector = ExternalConnector(ledger, "erp-connector")
    assert connector.import_event(event("e1")) is True
    assert connector.import_event(event("e1")) is False
    with pytest.raises(PermissionError, match="source"):
        connector.import_event(event("e2", source="other"))
