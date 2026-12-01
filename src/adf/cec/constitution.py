"""CEC constitution and deterministic decision engine (W13-L1).

Hard constraints are evaluated before objectives: a missing spec blocks, a failed
hard gate rejects, an exceeded budget blocks, and necessary complexity growth is
reviewed rather than hidden.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

INVARIANTS = (
    "every change maps to an approved task",
    "no acceptance without execution evidence",
    "hard constraints are never averaged into a score",
    "necessary complexity growth is documented and reviewable",
    "the controller, not the agent, owns state transitions",
    "security-critical failure always rejects",
)


class Decision(StrEnum):
    ACCEPT = "ACCEPT"
    REVIEW = "REVIEW"
    REJECT = "REJECT"
    BLOCK = "BLOCK"


@dataclass(frozen=True)
class GateResult:
    name: str
    passed: bool
    hard: bool = True


def decide(
    gates: tuple[GateResult, ...],
    *,
    spec_present: bool,
    budget_exceeded: bool = False,
    complexity_delta: int = 0,
    security_critical_failed: bool = False,
) -> tuple[Decision, tuple[str, ...]]:
    if not spec_present:
        return Decision.BLOCK, ("specification is missing",)
    if budget_exceeded:
        return Decision.BLOCK, ("execution budget exceeded",)
    failed_hard = [gate.name for gate in gates if gate.hard and not gate.passed]
    if security_critical_failed:
        failed_hard.append("security-critical")
    if failed_hard:
        return Decision.REJECT, (f"failed gates: {sorted(failed_hard)}",)
    if complexity_delta > 0:
        return Decision.REVIEW, (f"complexity increased by {complexity_delta}",)
    return Decision.ACCEPT, ()
