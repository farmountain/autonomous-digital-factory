"""SLI/SLO measurement rules (Week 5 Day 1)."""

import pytest

from adf.reliability.slo import (
    SLO,
    Measurement,
    SLISpec,
    SLORegistry,
    load_slo_config,
)


def spec(**overrides):
    base = dict(
        name="workflow_completion",
        description="d",
        numerator="done",
        denominator="started",
        window_seconds=3600,
        exclusions=("cancelled",),
    )
    base.update(overrides)
    return SLISpec(**base)


def test_empty_window_is_not_perfect_availability():
    measurement = Measurement(good=0, total=0)

    result = SLO(spec(), 0.99).evaluate(measurement)

    assert result["ratio"] is None
    assert result["met"] is None
    assert result["insufficient_data"] is True


def test_exclusions_leave_the_denominator():
    measurement = Measurement(good=90, total=100, excluded=10)

    assert measurement.eligible == 90
    assert measurement.ratio == 1.0


def test_exclusion_larger_than_sample_is_rejected():
    with pytest.raises(ValueError, match="excluded"):
        Measurement(good=1, total=2, excluded=3)


def test_good_cannot_exceed_total():
    with pytest.raises(ValueError, match="good events"):
        Measurement(good=5, total=4)


def test_negative_counts_are_rejected():
    with pytest.raises(ValueError):
        Measurement(good=-1, total=4)


def test_ratio_meets_and_misses_target():
    slo = SLO(spec(), 0.99)

    assert slo.evaluate(Measurement(good=99, total=100))["met"] is True
    assert slo.evaluate(Measurement(good=98, total=100))["met"] is False


def test_target_must_be_a_probability():
    for target in (0, -0.1, 1.5):
        with pytest.raises(ValueError):
            SLO(spec(), target)


def test_window_must_be_positive():
    with pytest.raises(ValueError, match="window_seconds"):
        spec(window_seconds=0)


def test_numerator_and_denominator_are_required():
    with pytest.raises(ValueError):
        spec(numerator="")


def test_registry_rejects_duplicate_sli():
    registry = SLORegistry().add(SLO(spec(), 0.99))

    with pytest.raises(ValueError, match="duplicate"):
        registry.add(SLO(spec(), 0.9))


def test_registry_missing_measurement_blocks_all_met():
    registry = SLORegistry().add(SLO(spec(), 0.99))
    registry = registry.add(SLO(spec(name="other"), 0.9))

    result = registry.evaluate({"workflow_completion": Measurement(99, 100)})

    assert result["missing_measurements"] == ["other"]
    assert result["all_met"] is False


def test_registry_all_met_only_when_every_slo_passes():
    registry = SLORegistry().add(SLO(spec(), 0.99))

    result = registry.evaluate({"workflow_completion": Measurement(99, 100)})

    assert result["all_met"] is True


def test_repository_config_loads_and_is_coherent():
    registry = load_slo_config("config/reliability/slo.yaml")

    assert set(registry.slos) == {
        "workflow_completion",
        "task_acceptance",
        "recovery_success",
        "evidence_completeness",
        "approval_latency_compliance",
        "release_success",
    }
    assert registry.slos["evidence_completeness"].target == 1.0


def test_empty_config_is_rejected(tmp_path):
    path = tmp_path / "slo.yaml"
    path.write_text("slis: []\n")

    with pytest.raises(ValueError, match="no SLIs"):
        load_slo_config(path)
