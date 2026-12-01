"""W13-L9 — LangGraph boundary routing and idempotency."""

from __future__ import annotations

import pytest

from adf.cec.constitution import Decision
from adf.cec.langgraph_boundary import (
    IdempotentNode,
    checkpoint,
    restore,
    route_after,
)


def test_route_maps_each_decision():
    assert route_after(Decision.ACCEPT) == "done"
    assert route_after(Decision.REJECT) == "repair"
    assert route_after(Decision.REVIEW) == "human_review"
    assert route_after(Decision.BLOCK) == "human_review"


def test_node_is_idempotent_per_key():
    node = IdempotentNode()
    calls = []
    first = node.run("k", lambda: calls.append(1) or "ok")
    second = node.run("k", lambda: calls.append(1) or "ok")
    assert first == ("ok", True)
    assert second == ("ok", False)
    assert len(calls) == 1


def test_checkpoint_and_restore_preserve_required_state():
    state = {
        "task_id": "T1",
        "constraints": ("c",),
        "failed_tests": ["t"],
        "next_action": "repair",
    }
    saved = checkpoint(state)
    restored = restore({"task_id": "T1", "constraints": ("c",)}, saved)
    assert restored["failed_tests"] == ["t"]
    assert restored["next_action"] == "repair"


def test_negative_checkpoint_missing_field_is_rejected():
    with pytest.raises(ValueError, match="missing"):
        checkpoint({"task_id": "T1"})
