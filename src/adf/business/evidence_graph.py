"""Business evidence graph for a transaction (W10-G16).

The graph links a transaction to the capability that executed it, the approval,
the ERP record, the independent verification and the settlement. A transaction is
only evidence-complete when every required node is present and linked.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class EvidenceNode:
    node_id: str
    node_type: str
    tenant_id: str
    reference: str


@dataclass(frozen=True)
class EvidenceEdge:
    source_id: str
    relation: str
    target_id: str


class BusinessEvidenceGraph:
    def __init__(self) -> None:
        self.nodes: dict[str, EvidenceNode] = {}
        self.edges: list[EvidenceEdge] = []

    def add_node(self, node: EvidenceNode) -> None:
        if node.node_id in self.nodes:
            raise ValueError(f"node {node.node_id} already exists")
        self.nodes[node.node_id] = node

    def link(self, source_id: str, relation: str, target_id: str) -> None:
        if source_id not in self.nodes or target_id not in self.nodes:
            raise ValueError("both endpoints must exist")
        if self.nodes[source_id].tenant_id != self.nodes[target_id].tenant_id:
            raise PermissionError("cross-tenant evidence link is not allowed")
        self.edges.append(EvidenceEdge(source_id, relation, target_id))

    def provenance(self, transaction_id: str) -> tuple[EvidenceNode, ...]:
        if transaction_id not in self.nodes:
            raise ValueError(f"unknown transaction {transaction_id}")
        seen = {transaction_id}
        frontier = [transaction_id]
        while frontier:
            current = frontier.pop()
            for edge in self.edges:
                if edge.source_id == current and edge.target_id not in seen:
                    seen.add(edge.target_id)
                    frontier.append(edge.target_id)
        return tuple(self.nodes[node_id] for node_id in sorted(seen))

    def complete(self, transaction_id: str, required_types: tuple[str, ...]) -> bool:
        present = {node.node_type for node in self.provenance(transaction_id)}
        return all(node_type in present for node_type in required_types)

    def digest(self, transaction_id: str) -> str:
        material = json.dumps(
            [
                [node.node_id, node.node_type, node.reference]
                for node in self.provenance(transaction_id)
            ],
            sort_keys=True,
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()
