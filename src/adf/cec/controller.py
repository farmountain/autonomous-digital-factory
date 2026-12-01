"""CEC controller: exclusive state ownership and decision routing (W13-L7).

Only the controller mutates workflow state. Agents request transitions; the
controller validates them against the state machine and the decision engine and
records every event.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from adf.cec.constitution import Decision, GateResult, decide
from adf.cec.workflow import Workflow, WorkflowState, route


@dataclass
class Controller:
    workflow: Workflow = field(default_factory=Workflow)
    events: list[dict] = field(default_factory=list)

    def request(self, target: WorkflowState) -> None:
        if target not in self._allowed():
            raise PermissionError(
                f"transition {self.workflow.state} -> {target} "
                "is not requested through the controller"
            )
        self.workflow.advance(target)
        self.events.append({"event": "TRANSITION", "to": target.value})

    def _allowed(self) -> set[WorkflowState]:
        from adf.cec.workflow import ALLOWED

        return ALLOWED[self.workflow.state]

    def evaluate(
        self,
        gates: tuple[GateResult, ...],
        *,
        spec_present: bool,
        budget_exceeded: bool = False,
        complexity_delta: int = 0,
        security_critical_failed: bool = False,
    ) -> tuple[Decision, str]:
        decision, reasons = decide(
            gates,
            spec_present=spec_present,
            budget_exceeded=budget_exceeded,
            complexity_delta=complexity_delta,
            security_critical_failed=security_critical_failed,
        )
        self.events.append(
            {"event": "DECISION", "decision": decision.value, "reasons": list(reasons)}
        )
        return decision, route(decision)
