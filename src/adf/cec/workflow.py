"""Engineering workflow and tool-role matrix (W13-L6).

OpenSpec owns what, GitNexus owns where/impact, Superpowers owns how, CEC owns
whether/when, Claude Code executes. The workflow state machine routes a CEC
decision to done, repair or human review.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from enum import StrEnum

from adf.cec.constitution import Decision


class WorkflowState(StrEnum):
    INTAKE = "INTAKE"
    SPECIFIED = "SPECIFIED"
    IMPACT_ANALYZED = "IMPACT_ANALYZED"
    PLANNED = "PLANNED"
    TEST_DEFINED = "TEST_DEFINED"
    IMPLEMENTING = "IMPLEMENTING"
    TESTING = "TESTING"
    VERIFIED = "VERIFIED"
    ENTROPY_CHECK = "ENTROPY_CHECK"
    INTEGRITY_CHECK = "INTEGRITY_CHECK"
    COMMITTED = "COMMITTED"
    HUMAN_REVIEW = "HUMAN_REVIEW"


ALLOWED = {
    WorkflowState.INTAKE: {WorkflowState.SPECIFIED},
    WorkflowState.SPECIFIED: {
        WorkflowState.IMPACT_ANALYZED,
        WorkflowState.HUMAN_REVIEW,
    },
    WorkflowState.IMPACT_ANALYZED: {WorkflowState.PLANNED},
    WorkflowState.PLANNED: {WorkflowState.TEST_DEFINED, WorkflowState.HUMAN_REVIEW},
    WorkflowState.TEST_DEFINED: {WorkflowState.IMPLEMENTING},
    WorkflowState.IMPLEMENTING: {WorkflowState.TESTING},
    WorkflowState.TESTING: {WorkflowState.VERIFIED, WorkflowState.HUMAN_REVIEW},
    WorkflowState.VERIFIED: {WorkflowState.ENTROPY_CHECK},
    WorkflowState.ENTROPY_CHECK: {
        WorkflowState.INTEGRITY_CHECK,
        WorkflowState.HUMAN_REVIEW,
    },
    WorkflowState.INTEGRITY_CHECK: {
        WorkflowState.COMMITTED,
        WorkflowState.HUMAN_REVIEW,
    },
    WorkflowState.COMMITTED: set(),
    WorkflowState.HUMAN_REVIEW: {WorkflowState.IMPLEMENTING},
}


@dataclass
class Workflow:
    state: WorkflowState = WorkflowState.INTAKE

    def advance(self, target: WorkflowState) -> None:
        if target not in ALLOWED[self.state]:
            raise ValueError(f"illegal workflow transition {self.state} -> {target}")
        self.state = target


def route(decision: Decision) -> str:
    if decision is Decision.ACCEPT:
        return "commit"
    if decision is Decision.REVIEW:
        return "human_review"
    if decision is Decision.REJECT:
        return "repair"
    return "blocked"


@dataclass(frozen=True)
class Component:
    name: str
    responsibility: str
    executable: str


COMPONENTS = (
    Component("OpenSpec", "what: requirements and acceptance", "openspec"),
    Component("GitNexus", "where: impact and call graph", "gitnexus"),
    Component("Superpowers", "how: design, TDD, review", "claude"),
    Component("CEC", "whether/when: gates and state", "cec"),
    Component("Claude Code", "execute", "claude"),
)


def availability() -> dict[str, bool]:
    return {
        component.name: shutil.which(component.executable) is not None
        for component in COMPONENTS
    }
