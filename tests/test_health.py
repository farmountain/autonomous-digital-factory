"""Health and readiness semantics (Week 5 Day 1)."""

import pytest

from adf.reliability.health import HealthRegistry, HealthStatus


def registry_with(*names, critical=True):
    registry = HealthRegistry()
    for name in names:
        registry.register(name, critical=critical)
    return registry


def test_unknown_critical_dependency_blocks_readiness():
    registry = registry_with("postgres")

    assert registry.ready() is False
    assert registry.blocking() == ["postgres"]


def test_all_critical_healthy_is_ready():
    registry = registry_with("postgres", "ledger")
    registry.record("postgres", HealthStatus.HEALTHY)
    registry.record("ledger", HealthStatus.HEALTHY)

    assert registry.ready() is True
    assert registry.blocking() == []


def test_degraded_critical_dependency_is_not_ready():
    registry = registry_with("postgres")
    registry.record("postgres", HealthStatus.DEGRADED)

    assert registry.ready() is False


def test_non_critical_dependency_does_not_block_readiness():
    registry = registry_with("postgres")
    registry.register("otel-collector", critical=False)
    registry.record("postgres", HealthStatus.HEALTHY)
    registry.record("otel-collector", HealthStatus.UNAVAILABLE)

    assert registry.ready() is True


def test_liveness_ignores_dependencies_but_not_the_process():
    registry = registry_with("postgres")

    assert registry.live is True
    registry.process_alive = False

    assert registry.live is False
    assert registry.ready() is False


def test_recording_an_unknown_dependency_raises():
    with pytest.raises(KeyError):
        registry_with("postgres").record("redis", HealthStatus.HEALTHY)


def test_snapshot_reports_each_dependency_and_the_verdicts():
    registry = registry_with("postgres")
    registry.record("postgres", HealthStatus.HEALTHY)

    snapshot = registry.snapshot()

    assert snapshot["dependencies"] == {"postgres": "HEALTHY"}
    assert snapshot["ready"] is True
    assert snapshot["live"] is True
