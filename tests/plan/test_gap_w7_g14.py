"""Gap closure — W7-G14 crash recovery without duplicate effects."""

from __future__ import annotations

from pathlib import Path

from adf.tenants.factory import MultiTenantFactory
from adf.tenants.locking import LockTable
from adf.tenants.operations import FailureIsolator, UsageLedger
from adf.tenants.recovery import run_recoverable
from adf.tenants.scheduler import Job, QuotaScheduler, Resource


def factory(worker, jobs: int = 3) -> MultiTenantFactory:
    quota = Resource(cpu=10, cost_usd=1000.0)
    scheduler = QuotaScheduler(capacity=quota, quotas={"tenant-a": quota})
    for index in range(jobs):
        scheduler.submit(
            Job(
                job_id=f"j{index}",
                tenant_id="tenant-a",
                project_id=f"p{index}",
                priority=1,
                required=Resource(cpu=1, cost_usd=0.1),
            )
        )
    return MultiTenantFactory(
        scheduler=scheduler,
        locks=LockTable(),
        isolator=FailureIsolator(threshold=3),
        ledger=UsageLedger(),
        worker=worker,
    )


def test_resume_skips_completed_jobs_and_does_not_duplicate(tmp_path: Path):
    calls: list[str] = []

    def worker(job: Job) -> None:
        calls.append(job.job_id)

    engine = factory(worker)
    first = run_recoverable(engine, tmp_path / "ckpt.json", max_jobs=1)
    assert first.completed == ["j0"]

    second = run_recoverable(engine, tmp_path / "ckpt.json")
    assert second.completed == ["j0", "j1", "j2"]
    assert calls == ["j0", "j1", "j2"]
    assert len(second.ledger_events) == 3


def test_failure_is_recorded_and_does_not_block_the_rest(tmp_path: Path):
    def worker(job: Job) -> None:
        if job.job_id == "j1":
            raise RuntimeError("boom")

    checkpoint = run_recoverable(factory(worker), tmp_path / "ckpt.json")
    assert checkpoint.completed == ["j0", "j2"]
    assert "j1" in checkpoint.failed
    assert len(checkpoint.ledger_events) == 2
