"""Gap closure — W10-G16 business evidence graph."""

from __future__ import annotations

import pytest

from adf.business.evidence_graph import BusinessEvidenceGraph, EvidenceNode

REQUIRED = ("capability", "approval", "erp_record", "verification", "settlement")


def graph() -> BusinessEvidenceGraph:
    item = BusinessEvidenceGraph()
    for node_id, node_type in (
        ("tx-1", "transaction"),
        ("cap-1", "capability"),
        ("ap-1", "approval"),
        ("erp-1", "erp_record"),
        ("ver-1", "verification"),
        ("set-1", "settlement"),
    ):
        item.add_node(EvidenceNode(node_id, node_type, "tenant-a", f"ref:{node_id}"))
    for target in ("cap-1", "ap-1", "erp-1", "ver-1", "set-1"):
        item.link("tx-1", "HAS", target)
    return item


def test_complete_graph_has_every_required_node():
    item = graph()
    assert item.complete("tx-1", REQUIRED) is True
    assert {node.node_type for node in item.provenance("tx-1")} == {
        "transaction",
        *REQUIRED,
    }


def test_negative_missing_verification_breaks_completeness():
    item = BusinessEvidenceGraph()
    item.add_node(EvidenceNode("tx-1", "transaction", "tenant-a", "r"))
    item.add_node(EvidenceNode("cap-1", "capability", "tenant-a", "r"))
    item.link("tx-1", "HAS", "cap-1")
    assert item.complete("tx-1", REQUIRED) is False


def test_negative_cross_tenant_link_is_denied():
    item = graph()
    item.add_node(EvidenceNode("other", "settlement", "tenant-b", "r"))
    with pytest.raises(PermissionError, match="cross-tenant"):
        item.link("tx-1", "HAS", "other")


def test_digest_binds_the_provenance():
    item = graph()
    before = item.digest("tx-1")
    item.add_node(EvidenceNode("extra", "note", "tenant-a", "r"))
    item.link("tx-1", "HAS", "extra")
    assert item.digest("tx-1") != before
