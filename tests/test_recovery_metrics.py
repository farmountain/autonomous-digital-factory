"""Recovery counters (Week 5 Day 1)."""

from adf.reliability.recovery_metrics import RecoveryMetrics


def test_empty_metrics_report_unknown_rates():
    snapshot = RecoveryMetrics().snapshot()

    assert snapshot["recovery_rate"] is None
    assert snapshot["unresolved_rate"] is None


def test_counters_and_rates():
    metrics = RecoveryMetrics()
    metrics.record_attempt("TIMEOUT")
    metrics.record_attempt("UNKNOWN_OUTCOME")
    metrics.record_recovered()
    metrics.record_unresolved()
    metrics.record_duplicate_blocked()

    snapshot = metrics.snapshot()

    assert snapshot["attempts"] == 2
    assert snapshot["recovery_rate"] == 0.5
    assert snapshot["unresolved_rate"] == 0.5
    assert snapshot["duplicate_effects_blocked"] == 1
    assert snapshot["by_failure_class"] == {"TIMEOUT": 1, "UNKNOWN_OUTCOME": 1}


def test_attempts_without_class_are_not_bucketed():
    metrics = RecoveryMetrics()
    metrics.record_attempt()

    assert metrics.snapshot()["by_failure_class"] == {}


def test_escalations_are_separate_from_unresolved():
    metrics = RecoveryMetrics()
    metrics.record_attempt()
    metrics.record_escalated()

    assert metrics.snapshot()["escalated"] == 1
    assert metrics.snapshot()["unresolved"] == 0
