"""LangGraph boundary for CEC (W13-L9).

CEC is a control plane, not a LangGraph agent. The workflow calls the controller
and routes on its decision; node execution is idempotent and checkpoint state
keeps the original task, constraints and failed tests.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from adf.cec.constitution import Decision

REQUIRED_STATE = ("task_id", "constraints", "failed_tests", "next_action")


def route_after(decision: Decision) -> str:
    return {
        Decision.ACCEPT: "done",
        Decision.REVIEW: "human_review",
        Decision.REJECT: "repair",
        Decision.BLOCK: "human_review",
    }[decision]


@dataclass
class IdempotentNode:
    _results: dict[str, object] = field(default_factory=dict)

    def run(self, key: str, action: Callable[[], object]) -> tuple[object, bool]:
        if key in self._results:
            return self._results[key], False
        result = action()
        self._results[key] = result
        return result, True


def checkpoint(state: dict) -> dict:
    missing = [key for key in REQUIRED_STATE if key not in state]
    if missing:
        raise ValueError(f"checkpoint is missing: {missing}")
    return {key: state[key] for key in REQUIRED_STATE}


def restore(state: dict, checkpoint_state: dict) -> dict:
    merged = dict(state)
    merged.update(checkpoint_state)
    return merged
