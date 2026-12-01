"""W11-D2 — capability graph and provider-scoped verification."""

from __future__ import annotations

import pytest

from adf.network.graph import CapabilityGraph


def graph() -> CapabilityGraph:
    item = CapabilityGraph()
    item.add_provider("provider-a", "Logistics A")
    item.add_provider("provider-b", "Logistics B")
    item.add_agent("agent-a", "provider-a")
    item.add_agent("agent-b", "provider-b")
    item.add_capability("BOOK_SHIPMENT", "agent-a")
    item.add_capability("TRACK_SHIPMENT", "agent-a")
    item.add_capability("BOOK_SHIPMENT_B", "agent-b")
    return item


def test_graph_resolves_capability_to_provider():
    item = graph()
    assert item.provider_of("BOOK_SHIPMENT") == "provider-a"
    assert set(item.find()) == {"BOOK_SHIPMENT", "TRACK_SHIPMENT", "BOOK_SHIPMENT_B"}


def test_verification_by_another_org_marks_the_capability_verified():
    item = graph()
    item.verify_capability(
        "BOOK_SHIPMENT", verifier_id="auditor", provider_id="provider-a"
    )
    assert item.find(verified_only=True) == ("BOOK_SHIPMENT",)


def test_negative_provider_cannot_verify_its_own_capability():
    item = graph()
    with pytest.raises(PermissionError, match="cannot verify"):
        item.verify_capability(
            "BOOK_SHIPMENT", verifier_id="provider-a", provider_id="provider-a"
        )
    assert item.find(verified_only=True) == ()


def test_negative_unknown_nodes_are_rejected():
    item = graph()
    with pytest.raises(ValueError, match="unknown provider"):
        item.add_agent("agent-x", "provider-z")
    with pytest.raises(ValueError, match="unknown agent"):
        item.add_capability("CAP", "agent-z")
    with pytest.raises(ValueError, match="unknown capability"):
        item.verify_capability("CAP", verifier_id="auditor", provider_id="provider-a")
