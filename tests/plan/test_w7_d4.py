"""W7-D4 — quota scheduler and tenant fairness."""

from __future__ import annotations

import pytest

from adf.tenants.scheduler import Job, QuotaScheduler, Resource


def job(
    job_id: str,
    tenant: str,
    *,
    cpu: float = 1.0,
    priority: int = 1,
    project: str = "p",
) -> Job:
    return Job(
        job_id=job_id,
        tenant_id=tenant,
        project_id=project,
        priority=priority,
        required=Resource(cpu=cpu),
    )


def test_priority_is_respected_within_a_tenant():
    scheduler = QuotaScheduler(
        capacity=Resource(cpu=10),
        quotas={"tenant-a": Resource(cpu=10)},
    )
    scheduler.submit(job("low", "tenant-a", priority=1))
    scheduler.submit(job("high", "tenant-a", priority=9))
    assert scheduler.schedule() == ["high", "low"]


def test_two_tenants_are_interleaved_not_starved():
    scheduler = QuotaScheduler(
        capacity=Resource(cpu=10),
        quotas={
            "tenant-a": Resource(cpu=10),
            "tenant-b": Resource(cpu=10),
        },
    )
    for index in range(4):
        scheduler.submit(job(f"a-{index}", "tenant-a"))
    scheduler.submit(job("b-0", "tenant-b"))
    order = scheduler.schedule()
    assert order.index("b-0") <= 1
    assert len(order) == 5


def test_quota_excess_is_rejected_and_capacity_is_bounded():
    scheduler = QuotaScheduler(
        capacity=Resource(cpu=3),
        quotas={"tenant-a": Resource(cpu=2), "tenant-b": Resource(cpu=2)},
    )
    scheduler.submit(job("a-1", "tenant-a"))
    scheduler.submit(job("a-2", "tenant-a"))
    scheduler.submit(job("a-3", "tenant-a"))
    scheduler.submit(job("b-1", "tenant-b"))
    admitted = scheduler.schedule()
    assert set(admitted) == {"a-1", "a-2", "b-1"}
    assert scheduler.jobs["a-3"].status == "QUOTA_EXCEEDED"
    usage = scheduler.usage_by_tenant()
    assert usage["tenant-a"].cpu == 2
    assert usage["tenant-b"].cpu == 1


def test_negative_unknown_tenant_and_duplicate_job_are_rejected():
    scheduler = QuotaScheduler(capacity=Resource(cpu=1), quotas={})
    with pytest.raises(ValueError, match="unknown tenant"):
        scheduler.submit(job("j", "tenant-x"))
    scheduler = QuotaScheduler(
        capacity=Resource(cpu=2), quotas={"tenant-a": Resource(cpu=2)}
    )
    scheduler.submit(job("j", "tenant-a"))
    with pytest.raises(ValueError, match="already submitted"):
        scheduler.submit(job("j", "tenant-a"))


def test_negative_resource_values_cannot_be_negative():
    with pytest.raises(ValueError, match="cannot be negative"):
        Resource(cpu=-1)
