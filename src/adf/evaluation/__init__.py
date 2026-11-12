"""Week 6 evaluation substrate."""

from adf.evaluation.engine import evaluate, evaluate_dict
from adf.evaluation.evidence_reader import (
    Evidence,
    EvidenceError,
    canonical_digest,
    read_evidence,
    verify_digest,
)
from adf.evaluation.evidence_registry import (
    EvidenceClass,
    EvidenceRecord,
    EvidenceRegistry,
    EvidenceUnsupportedClaim,
)
from adf.evaluation.models import (
    EVALUATOR_VERSION,
    SCHEMA_VERSION,
    CostMetrics,
    EvaluationResult,
    EvaluationStatus,
    HardGate,
    QualityMetrics,
)
from adf.evaluation.regression import (
    ArmResult,
    RegressionPolicy,
    RegressionReport,
    compare,
)
from adf.evaluation.store import EvaluationStore

__all__ = [
    "ArmResult",
    "CostMetrics",
    "EVALUATOR_VERSION",
    "EvaluationResult",
    "EvaluationStatus",
    "EvaluationStore",
    "Evidence",
    "EvidenceClass",
    "EvidenceRecord",
    "EvidenceRegistry",
    "EvidenceUnsupportedClaim",
    "EvidenceError",
    "HardGate",
    "QualityMetrics",
    "RegressionPolicy",
    "RegressionReport",
    "SCHEMA_VERSION",
    "canonical_digest",
    "compare",
    "evaluate",
    "evaluate_dict",
    "read_evidence",
    "verify_digest",
]
