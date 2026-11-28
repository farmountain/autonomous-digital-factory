"""Multi-tenant factory round: scheduler + locks + breakers + cost (W7-D7).

One round admits jobs through the quota scheduler, runs at most one job per
project (lock + busy-project guard), isolates a failing tenant behind its own
breaker, and attributes cost per tenant. The capstone asserts the invariants
across three tenants; it is an in-process integration, not a distributed
deployment.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from adf.tenants.locking import LockConflict, LockTable
from adf.tenants.operations import FailureIsolator, UsageEvent, UsageLedger
from adf.tenants.scheduler import Job, QuotaScheduler


@dataclass
class FactoryResult:
    processed: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    deferred: dict[str, str] = field(default_factory=dict)
    ledger: dict = field(default_factory=dict)
    breakers: dict[str, str] = field(default_factory=dict)


Worker = Callable[[Job], None]


class MultiTenantFactory:
    def __init__(
        self,
        scheduler: QuotaScheduler,
        locks: LockTable,
        isolator: FailureIsolator,
        ledger: UsageLedger,
        worker: Worker,
    ) -> None:
        self.scheduler = scheduler
        self.locks = locks
        self.isolator = isolator
        self.ledger = ledger
        self.worker = worker

    def run(self, *, now: float = 0.0) -> FactoryResult:
        result = FactoryResult()
        busy_projects: set[str] = set()
        for job_id in self.scheduler.schedule():
            job = self.scheduler.jobs[job_id]
            project_key = f"{job.tenant_id}:{job.project_id}"
            if project_key in busy_projects:
                result.deferred[job_id] = "project busy in this round"
                continue
            try:
                self.isolator.require(job.tenant_id)
            except Exception as error:  # noqa: BLE001 - reported, not swallowed
                result.deferred[job_id] = str(error)
                continue
            try:
                lock = self.locks.acquire(
                    project_key, job.tenant_id, job.job_id, now=now, ttl_s=60
                )
            except LockConflict as error:
                result.deferred[job_id] = str(error)
                continue
            busy_projects.add(project_key)
            try:
                self.worker(job)
                result.processed.append(job_id)
                self.isolator.record_success(job.tenant_id)
                self.ledger.add(
                    UsageEvent(
                        event_id=f"{job_id}:attempt",
                        tenant_id=job.tenant_id,
                        project_id=job.project_id,
                        workflow_id=f"wf:{job.project_id}",
                        task_id=job.job_id,
                        agent_id="factory-worker",
                        provider="local",
                        estimated_usd=job.required.cost_usd,
                    )
                )
            except Exception as error:  # noqa: BLE001 - recorded as a failure
                self.isolator.record_failure(job.tenant_id)
                result.failed[job_id] = str(error)
            finally:
                self.locks.release(lock, now=now)
        result.ledger = self.ledger.by_tenant()
        result.breakers = self.isolator.state()
        return result
