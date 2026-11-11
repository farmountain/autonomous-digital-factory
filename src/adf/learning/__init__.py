"""Week 6 controlled self-improvement."""

from adf.learning.experiment import (
    ExperimentBudget,
    ExperimentRecord,
    ExperimentSpec,
    ExperimentStatus,
    RunRecord,
    RunStatus,
    run_experiment,
)
from adf.learning.hypothesis import (
    BenchmarkManifest,
    CandidateType,
    Hypothesis,
    ImprovementCandidate,
    ProtectedControlModification,
)
from adf.learning.lifecycle import ALLOWED, IllegalTransition, State, advance
from adf.learning.promotion_gate import PromotionOutcome, evaluate_promotion

__all__ = [
    "ALLOWED",
    "BenchmarkManifest",
    "CandidateType",
    "ExperimentBudget",
    "ExperimentRecord",
    "ExperimentSpec",
    "ExperimentStatus",
    "Hypothesis",
    "IllegalTransition",
    "ImprovementCandidate",
    "PromotionOutcome",
    "ProtectedControlModification",
    "RunRecord",
    "RunStatus",
    "State",
    "advance",
    "evaluate_promotion",
    "run_experiment",
]
