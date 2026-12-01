"""Business capability graph (W11-D2).

Nodes: organization, agent, capability. Edges: OWNS, ADVERTISES, IMPLEMENTS.
A provider cannot mark its own capability verified; verification is recorded by a
different organization.
"""

from __future__ import annotations

import networkx as nx


class CapabilityGraph:
    def __init__(self) -> None:
        self.graph = nx.MultiDiGraph()

    def add_provider(self, provider_id: str, name: str) -> None:
        if not provider_id:
            raise ValueError("provider id is required")
        self.graph.add_node(provider_id, node_type="ORGANIZATION", name=name)

    def add_agent(self, agent_id: str, provider_id: str) -> None:
        if provider_id not in self.graph:
            raise ValueError(f"unknown provider {provider_id}")
        self.graph.add_node(agent_id, node_type="AGENT")
        self.graph.add_edge(provider_id, agent_id, relation="OWNS")

    def add_capability(
        self, capability_id: str, agent_id: str, *, verified: bool = False
    ) -> None:
        if agent_id not in self.graph:
            raise ValueError(f"unknown agent {agent_id}")
        self.graph.add_node(capability_id, node_type="CAPABILITY", verified=verified)
        self.graph.add_edge(agent_id, capability_id, relation="ADVERTISES")

    def verify_capability(
        self, capability_id: str, *, verifier_id: str, provider_id: str
    ) -> None:
        if verifier_id == provider_id:
            raise PermissionError("a provider cannot verify its own capability")
        if capability_id not in self.graph:
            raise ValueError(f"unknown capability {capability_id}")
        self.graph.nodes[capability_id]["verified"] = True
        self.graph.nodes[capability_id]["verifier"] = verifier_id

    def find(self, *, verified_only: bool = False) -> tuple[str, ...]:
        return tuple(
            sorted(
                node
                for node, attrs in self.graph.nodes(data=True)
                if attrs.get("node_type") == "CAPABILITY"
                and (not verified_only or attrs.get("verified"))
            )
        )

    def provider_of(self, capability_id: str) -> str:
        for source, _, attrs in self.graph.in_edges(capability_id, data=True):
            if attrs.get("relation") == "ADVERTISES":
                for org, _, owns in self.graph.in_edges(source, data=True):
                    if owns.get("relation") == "OWNS":
                        return org
        raise ValueError(f"capability {capability_id} has no provider")
