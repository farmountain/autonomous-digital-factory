"""Provenance: one chain from business goal to production outcome.

Each link names its parent and carries the digest that identifies the artefact.
`validate()` reports missing links and dangling parents, so an evidence set that
skips a step cannot be presented as complete.
"""

from __future__ import annotations

from dataclasses import dataclass

LINKS = (
    "goal",
    "requirement",
    "criterion",
    "task",
    "execution",
    "commit",
    "artifact",
    "test_evidence",
    "security_evidence",
    "approval",
    "deployment",
    "production_outcome",
)


@dataclass(frozen=True)
class ProvenanceNode:
    kind: str
    identifier: str
    parent: str = ""
    digest: str = ""


def validate(nodes: tuple[ProvenanceNode, ...]) -> dict:
    kinds = [node.kind for node in nodes]
    missing = [kind for kind in LINKS if kind not in kinds]
    ids = {node.identifier for node in nodes}
    dangling = [
        node.identifier for node in nodes if node.parent and node.parent not in ids
    ]
    empty_digests = [
        node.identifier
        for node in nodes
        if node.kind in {"artifact", "test_evidence", "security_evidence"}
        and not node.digest
    ]
    return {
        "complete": not missing and not dangling and not empty_digests,
        "missing_links": missing,
        "dangling_parents": dangling,
        "missing_digests": empty_digests,
    }


def full_chain(prefix: str = "p") -> tuple[ProvenanceNode, ...]:
    """A complete chain for tests and the capstone; each link names its parent."""

    nodes = []
    parent = ""
    for kind in LINKS:
        identifier = f"{prefix}-{kind}"
        digest = (
            f"digest-{kind}"
            if kind
            in {
                "artifact",
                "test_evidence",
                "security_evidence",
            }
            else ""
        )
        nodes.append(ProvenanceNode(kind, identifier, parent, digest))
        parent = identifier
    return tuple(nodes)
