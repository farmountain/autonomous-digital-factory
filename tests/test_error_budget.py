"""Error-budget arithmetic and exhaustion policy (Week 5 Day 1)."""

import pytest

from adf.reliability.error_budget import BudgetPolicy, ErrorBudget, ExhaustionAction
from adf.reliability.slo import SLO, Measurement, SLISpec


def budget(target=0.99):
    spec = SLISpec(
        name="workflow_completion",
        description="d",
        numerator="done",
        denominator="started",
        window_seconds=3600,
    )
    return ErrorBudget(SLO(spec, target))


def test_allowed_bad_is_the_complement_of_the_target():
    assert budget().allowed_bad(Measurement(good=990, total=1000)) == pytest.approx(
        10.0
    )


def test_remaining_budget_decreases_with_bad_events():
    b = budget()

    assert b.remaining(Measurement(good=995, total=1000)) == pytest.approx(5.0)
    assert b.remaining(Measurement(good=1000, total=1000)) == pytest.approx(10.0)


def test_exhausted_at_exactly_zero_remaining():
    b = budget(target=0.9)

    assert b.remaining(Measurement(good=90, total=100)) == pytest.approx(0.0)
    assert b.exhausted(Measurement(good=90, total=100)) is True


def test_empty_window_is_exhausted_unknown_not_healthy():
    assert budget().exhausted(Measurement(good=0, total=0)) is True


def test_burn_rate_compares_bad_rate_to_allowance():
    b = budget(target=0.99)

    assert b.burn_rate(Measurement(good=99, total=100)) == pytest.approx(1.0)
    assert b.burn_rate(Measurement(good=98, total=100)) == pytest.approx(2.0)
    assert b.burn_rate(Measurement(good=0, total=0)) is None


def test_consumed_counts_bad_events_even_beyond_the_allowance():
    assert budget().consumed(Measurement(good=90, total=100)) == pytest.approx(10.0)


def test_policy_freezes_releases_on_exhaustion():
    policy = BudgetPolicy(on_exhaustion=ExhaustionAction.FREEZE_RELEASES)

    decision = policy.decide(budget(target=0.9), Measurement(good=90, total=100))

    assert decision["exhausted"] is True
    assert decision["action"] == "FREEZE_RELEASES"
    assert decision["blocks_new_work"] is True


def test_alert_only_does_not_block_work():
    policy = BudgetPolicy(on_exhaustion=ExhaustionAction.ALERT_ONLY)

    decision = policy.decide(budget(target=0.9), Measurement(good=80, total=100))

    assert decision["exhausted"] is True
    assert decision["blocks_new_work"] is False


def test_warning_and_critical_burn_rate_severities():
    policy = BudgetPolicy(warn_burn_rate=0.5, critical_burn_rate=1.0)

    ok = policy.decide(budget(), Measurement(good=998, total=1000))
    warning = policy.decide(budget(), Measurement(good=994, total=1000))
    critical = policy.decide(budget(), Measurement(good=985, total=1000))

    assert ok["severity"] == "OK"
    assert warning["severity"] == "WARNING"
    assert critical["severity"] == "CRITICAL"


def test_policy_threshold_validation():
    with pytest.raises(ValueError):
        BudgetPolicy(warn_burn_rate=0)
    with pytest.raises(ValueError):
        BudgetPolicy(warn_burn_rate=2.0, critical_burn_rate=1.0)


def test_exhaustion_policy_config_is_parseable():
    import yaml

    payload = yaml.safe_load(open("config/reliability/error_budget_policy.yaml"))

    assert payload["on_exhaustion"] == "FREEZE_RELEASES"
    assert len(payload["notes"]) >= 2


def test_perfect_target_has_no_defined_burn_rate():
    b = budget(target=1.0)

    assert b.burn_rate(Measurement(good=1, total=1)) is None


def test_every_alert_has_severity_owner_runbook_and_response_time():
    import yaml

    payload = yaml.safe_load(open("config/reliability/alerts.yaml"))

    assert payload["alerts"]
    for alert in payload["alerts"]:
        assert alert["severity"] in {"SEV-1", "SEV-2", "SEV-3", "SEV-4"}
        assert alert["owner"]
        assert alert["runbook"].startswith("docs/runbooks/")
        assert alert["response_minutes"] > 0
