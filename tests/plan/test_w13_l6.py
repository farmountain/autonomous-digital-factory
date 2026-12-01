"""W13-L6 — workflow routing and component roles."""

from __future__ import annotations

import pytest

from adf.cec.constitution import Decision
from adf.cec.workflow import (
    COMPONENTS,
    Workflow,
    WorkflowState,
    availability,
    route,
)


def test_route_maps_each_decision():
    assert route(Decision.ACCEPT) == "commit"
    assert route(Decision.REVIEW) == "human_review"
    assert route(Decision.REJECT) == "repair"
    assert route(Decision.BLOCK) == "blocked"


def test_workflow_reaches_commit_through_legal_transitions():
    workflow = Workflow()
    for target in (
        WorkflowState.SPECIFIED,
        WorkflowState.IMPACT_ANALYZED,
        WorkflowState.PLANNED,
        WorkflowState.TEST_DEFINED,
        WorkflowState.IMPLEMENTING,
        WorkflowState.TESTING,
        WorkflowState.VERIFIED,
        WorkflowState.ENTROPY_CHECK,
        WorkflowState.INTEGRITY_CHECK,
        WorkflowState.COMMITTED,
    ):
        workflow.advance(target)
    assert workflow.state is WorkflowState.COMMITTED


def test_component_matrix_covers_the_five_roles():
    names = {component.name for component in COMPONENTS}
    assert names == {"OpenSpec", "GitNexus", "Superpowers", "CEC", "Claude Code"}
    flags = availability()
    assert set(flags) == names
    assert all(isinstance(value, bool) for value in flags.values())


def test_negative_illegal_workflow_transition_is_rejected():
    with pytest.raises(ValueError, match="illegal"):
        Workflow().advance(WorkflowState.COMMITTED)
