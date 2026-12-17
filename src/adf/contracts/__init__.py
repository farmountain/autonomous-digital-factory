"""Canonical data contracts for ADF-X (GoalContract, ExecutionRecord, VerificationReceipt).

These are the frozen cross-system objects. Executor cannot mutate a frozen GoalContract.
VerificationReceipt is issued only by independent AVP gate.
"""

from adf.contracts.goal import GoalContract, AcceptanceCriterion, QualificationResult
from adf.contracts.receipt import VerificationReceipt, EngineResult, EngineStatus

__all__ = [
    "GoalContract",
    "AcceptanceCriterion",
    "QualificationResult",
    "VerificationReceipt",
    "EngineResult",
    "EngineStatus",
]
