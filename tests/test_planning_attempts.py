"""Attempt records are immutable and the metrics are computed from them."""

import pytest

from adf.planning.attempts import AttemptRecord, ScenarioRun, summarise


def record(
    scenario: str,
    attempt: int,
    resolved=(),
    persistent=(),
    introduced=(),
    scope=(),
    accepted=False,
    cost=None,
) -> AttemptRecord:
    return AttemptRecord(
        scenario=scenario,
        attempt=attempt,
        source="live" if attempt > 1 else "controlled",
        spec_digest="s" * 64,
        plan_digest=f"{scenario}-{attempt}",
        resolved_codes=tuple(resolved),
        persistent_codes=tuple(persistent),
        introduced_codes=tuple(introduced),
        scope_codes=tuple(scope),
        regression_free=not introduced and not scope,
        accepted=accepted,
        decision="ACCEPTED" if accepted else "REJECTED_INVALID",
        cost_usd=cost,
    )


def run(name: str, attempts, initial=("CYCLE",), final=(), decision="REJECTED_INVALID"):
    return ScenarioRun(
        scenario=name,
        initial_codes=tuple(initial),
        final_codes=tuple(final),
        decision=decision,
        exhausted=False,
        attempts=tuple(attempts),
        cost_usd=sum(a.cost_usd or 0 for a in attempts),
    )


def test_attempt_record_is_immutable():
    item = record("S", 1)

    with pytest.raises(ValueError):
        item.accepted = True


def test_summarise_computes_rates_from_records():
    runs = [
        run(
            "S1",
            [
                record("S1", 1, cost=0.01),
                record("S1", 2, resolved=("CYCLE",), accepted=True, cost=0.02),
            ],
            decision="ACCEPTED",
        ),
        run(
            "S2",
            [
                record("S2", 1),
                record("S2", 2, introduced=("UNKNOWN_DEPENDENCY",), cost=0.03),
            ],
            initial=("SECURITY_COVERAGE",),
            final=("SECURITY_COVERAGE",),
        ),
    ]

    metrics = summarise(runs)

    assert metrics["scenarios"] == 2
    assert metrics["repair_attempts"] == 2
    assert metrics["introduced_error_rate"] == 0.5
    assert metrics["regression_free_repair_rate"] == 0.5
    assert metrics["defect_resolution_rate"] == 0.5
    assert metrics["final_acceptance_rate"] == 0.5
    assert metrics["cost_per_regression_free_accept"] == 0.06
    assert metrics["regression_free_accepts"] == 1


def test_scope_and_constraint_preservation_are_tracked_separately():
    runs = [
        run(
            "S",
            [
                record("S", 1),
                record("S", 2, scope=("SCOPE_REDUCTION", "CONSTRAINT_LOOSENED")),
            ],
        )
    ]

    metrics = summarise(runs)

    assert metrics["scope_preservation_rate"] == 0.0
    assert metrics["constraint_preservation_rate"] == 0.0


def test_empty_experiment_returns_zero_rates():
    metrics = summarise([])

    assert metrics["scenarios"] == 0
    assert metrics["introduced_error_rate"] == 0.0
    assert metrics["cost_per_regression_free_accept"] is None
