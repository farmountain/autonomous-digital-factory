"""W13-L7 — controller ownership and decisions."""

from __future__ import annotations

import pytest

from adf.cec.constitution import Decision, GateResult
from adf.cec.controller import Controller
from adf.cec.workflow import WorkflowState


def test_controller_advances_through_legal_states_and_records_events():
    controller = Controller()
    controller.request(WorkflowState.SPECIFIED)
    controller.request(WorkflowState.IMPACT_ANALYZED)
    assert controller.workflow.state is WorkflowState.IMPACT_ANALYZED
    assert len(controller.events) == 2


def test_controller_evaluates_and_routes():
    controller = Controller()
    decision, route = controller.evaluate(
        (GateResult("tests", True),), spec_present=True
    )
    assert decision is Decision.ACCEPT
    assert route == "commit"
    assert controller.events[-1]["decision"] == "ACCEPT"


def test_negative_illegal_transition_is_rejected_by_the_controller():
    controller = Controller()
    with pytest.raises(PermissionError, match="not requested"):
        controller.request(WorkflowState.COMMITTED)


def test_negative_missing_spec_blocks():
    controller = Controller()
    assert controller.evaluate((), spec_present=False)[0] is Decision.BLOCK
