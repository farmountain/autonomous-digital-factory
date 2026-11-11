"""Week 5 failure model, bounded retry, circuit breaking, cancellation, events."""

from adf.reliability.backoff import CircuitBreaker, CircuitState, RetryBudget
from adf.reliability.cancellation import CancellationToken, CancelledError, Deadline
from adf.reliability.error_budget import BudgetPolicy, ErrorBudget, ExhaustionAction
from adf.reliability.events import (
    Event,
    EventSink,
    JsonlSink,
    NullSink,
    correlation_id,
    make_event,
    redact,
)
from adf.reliability.health import Dependency, HealthRegistry, HealthStatus
from adf.reliability.model import Failure, FailureClass, RetryDecision, classify, decide
from adf.reliability.recovery_metrics import RecoveryMetrics
from adf.reliability.slo import SLO, Measurement, SLISpec, SLORegistry, load_slo_config

__all__ = [
    "BudgetPolicy",
    "CircuitBreaker",
    "CircuitState",
    "CancellationToken",
    "CancelledError",
    "Deadline",
    "Dependency",
    "ErrorBudget",
    "ExhaustionAction",
    "HealthRegistry",
    "HealthStatus",
    "Measurement",
    "Event",
    "EventSink",
    "Failure",
    "FailureClass",
    "JsonlSink",
    "NullSink",
    "RetryBudget",
    "RecoveryMetrics",
    "RetryDecision",
    "SLO",
    "SLORegistry",
    "SLISpec",
    "classify",
    "correlation_id",
    "decide",
    "load_slo_config",
    "make_event",
    "redact",
]
