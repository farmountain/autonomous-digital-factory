"""W7-D7 — multi-tenant capstone: three tenants, faults, quotas, cost."""

from __future__ import annotations

from adf.tenants.factory import MultiTenantFactory
from adf.tenants.locking import LockTable
from adf.tenants.operations import FailureIsolator, UsageLedger
from adf.tenants.scheduler import Job, QuotaScheduler, Resource


def job(job_id: str, tenant: str, *, project: str = "p1", cost: float = 0.1) -> Job:
    return Job(
        job_id=job_id,
        tenant_id=tenant,
        project_id=project,
        priority=1,
        required=Resource(cpu=1, cost_usd=cost),
    )


def factory(worker, *, capacity=10, thresholds=None):
    tenants = {"tenant-a", "tenant-b", "tenant-c"}
    scheduler = QuotaScheduler(
        capacity=Resource(cpu=capacity, cost_usd=1000.0),
        quotas={tenant: Resource(cpu=capacity, cost_usd=1000.0) for tenant in tenants},
    )
    return MultiTenantFactory(
        scheduler=scheduler,
        locks=LockTable(),
        isolator=FailureIsolator(threshold=2),
        ledger=UsageLedger(),
        worker=worker,
    )


def test_three_tenants_run_and_cost_is_attributed_per_tenant():
    def worker(item: Job) -> None:
        assert item.tenant_id

    engine = factory(worker)
    for tenant in ("tenant-a", "tenant-b", "tenant-c"):
        engine.scheduler.submit(job(f"{tenant}-1", tenant))
    result = engine.run()
    assert sorted(result.processed) == ["tenant-a-1", "tenant-b-1", "tenant-c-1"]
    assert set(result.ledger) == {"tenant-a", "tenant-b", "tenant-c"}
    assert all(totals["estimated_usd"] == 0.1 for totals in result.ledger.values())


def test_one_failing_tenant_is_isolated_from_the_others():
    def worker(item: Job) -> None:
        if item.tenant_id == "tenant-b":
            raise RuntimeError("tenant-b worker crashed")

    engine = factory(worker)
    for index in range(3):
        engine.scheduler.submit(job(f"b-{index}", "tenant-b", project=f"p{index}"))
    engine.scheduler.submit(job("a-1", "tenant-a", project="pa"))
    engine.scheduler.submit(job("c-1", "tenant-c", project="pc"))
    result = engine.run()
    assert "a-1" in result.processed and "c-1" in result.processed
    assert result.breakers["tenant-b"] == "OPEN"
    assert result.breakers["tenant-a"] == "CLOSED"
    assert result.failed["b-0"] and result.failed["b-1"]
    assert any("breaker open" in reason for reason in result.deferred.values())


def test_second_job_on_a_busy_project_is_deferred():
    def worker(item: Job) -> None:
        assert item.project_id == "p1"

    engine = factory(worker)
    engine.scheduler.submit(job("a-1", "tenant-a", project="p1"))
    engine.scheduler.submit(job("a-2", "tenant-a", project="p1"))
    result = engine.run()
    assert result.processed == ["a-1"]
    assert result.deferred["a-2"] == "project busy in this round"


def test_quota_excess_is_never_executed():
    scheduler = QuotaScheduler(
        capacity=Resource(cpu=4, cost_usd=1000.0),
        quotas={"tenant-a": Resource(cpu=1, cost_usd=1000.0)},
    )
    engine = MultiTenantFactory(
        scheduler=scheduler,
        locks=LockTable(),
        isolator=FailureIsolator(threshold=2),
        ledger=UsageLedger(),
        worker=lambda item: None,
    )
    for index in range(4):
        engine.scheduler.submit(job(f"a-{index}", "tenant-a"))
    result = engine.run()
    assert result.processed == ["a-0"]
    assert (
        sum(
            1
            for item in engine.scheduler.jobs.values()
            if item.status == "QUOTA_EXCEEDED"
        )
        == 3
    )
    assert engine.ledger.totals("tenant-a")["events"] == 1


def test_negative_cross_tenant_work_is_rejected_by_the_factory():
    def worker(item: Job) -> None:
        if item.tenant_id == "tenant-b":
            raise PermissionError("tenant-a context cannot act on tenant-b")

    engine = factory(worker)
    engine.scheduler.submit(job("b-1", "tenant-b"))
    engine.scheduler.submit(job("a-1", "tenant-a"))
    result = engine.run()
    assert "a-1" in result.processed
    assert "tenant-a context cannot act" in result.failed["b-1"]


def test_negative_no_worker_may_run_without_a_lock_release():
    # A worker that raises still releases the lock; a later round can acquire it.
    def worker(item: Job) -> None:
        raise RuntimeError("boom")

    engine = factory(worker)
    engine.scheduler.submit(job("a-1", "tenant-a"))
    engine.run(now=0.0)
    assert engine.locks.holder("tenant-a:p1", now=0.0) is None
