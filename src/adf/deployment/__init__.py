"""Week 5 deployment governance."""

from adf.deployment.artifact import Artifact, ReleaseCandidate, sha256_file
from adf.deployment.canary import CanaryPolicy, CanaryVerdict, StageResult, evaluate
from adf.deployment.release import (
    Component,
    GateEvidence,
    ReleaseAuthorization,
    ReleaseDecision,
    ReleaseGate,
)
from adf.deployment.rollback import Migration, RollbackNotReady, RollbackPlan

__all__ = [
    "Artifact",
    "CanaryPolicy",
    "CanaryVerdict",
    "Component",
    "GateEvidence",
    "Migration",
    "ReleaseAuthorization",
    "ReleaseCandidate",
    "ReleaseDecision",
    "ReleaseGate",
    "RollbackNotReady",
    "RollbackPlan",
    "StageResult",
    "evaluate",
    "sha256_file",
]
