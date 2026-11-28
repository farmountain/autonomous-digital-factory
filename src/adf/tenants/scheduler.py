"""Hierarchical quota/fairness scheduler (W7-D4).

Admission is deterministic and bounded by two limits: the tenant's quota and
the factory's global capacity. Scheduling proceeds in rounds, one job per
tenant per round, so a tenant with a large backlog cannot starve the others.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Resource:
    cpu: float = 0.0
    memory_mb: int = 0
    cost_usd: float = 0.0

    def __post_init__(self) -> None:
        if self.cpu < 0 or self.memory_mb < 0 or self.cost_usd < 0:
            raise ValueError("resource values cannot be negative")

    def fits(self, other: Resource) -> bool:
        return (
            self.cpu <= other.cpu
            and self.memory_mb <= other.memory_mb
            and self.cost_usd <= other.cost_usd
        )

    def __add__(self, other: Resource) -> Resource:
        return Resource(
            self.cpu + other.cpu,
            self.memory_mb + other.memory_mb,
            self.cost_usd + other.cost_usd,
        )

    def __sub__(self, other: Resource) -> Resource:
        return Resource(
            max(0.0, self.cpu - other.cpu),
            max(0, self.memory_mb - other.memory_mb),
            max(0.0, self.cost_usd - other.cost_usd),
        )


@dataclass
class Job:
    job_id: str
    tenant_id: str
    project_id: str
    priority: int
    required: Resource
    status: str = "PENDING"


@dataclass
class QuotaScheduler:
    capacity: Resource
    quotas: dict[str, Resource]
    jobs: dict[str, Job] = field(default_factory=dict)
    admitted_order: list[str] = field(default_factory=list)
    rejected: dict[str, str] = field(default_factory=dict)

    def submit(self, job: Job) -> None:
        if job.tenant_id not in self.quotas:
            raise ValueError(f"unknown tenant {job.tenant_id}")
        if job.job_id in self.jobs:
            raise ValueError(f"job {job.job_id} already submitted")
        self.jobs[job.job_id] = job

    def schedule(self) -> list[str]:
        usage: dict[str, Resource] = {tenant: Resource() for tenant in self.quotas}
        used = Resource()
        pending_by_tenant: dict[str, list[Job]] = {}
        for job in self.jobs.values():
            if job.status == "PENDING":
                pending_by_tenant.setdefault(job.tenant_id, []).append(job)
        for jobs in pending_by_tenant.values():
            jobs.sort(key=lambda item: (-item.priority, item.job_id))

        progress = True
        while progress:
            progress = False
            for tenant in sorted(pending_by_tenant):
                queue = pending_by_tenant[tenant]
                if not queue:
                    continue
                job = queue[0]
                quota = self.quotas[tenant]
                if not (usage[tenant] + job.required).fits(quota):
                    continue
                if not (used + job.required).fits(self.capacity):
                    continue
                job.status = "RUNNING"
                queue.pop(0)
                usage[tenant] = usage[tenant] + job.required
                used = used + job.required
                self.admitted_order.append(job.job_id)
                progress = True

        for queue in pending_by_tenant.values():
            for job in queue:
                quota = self.quotas[job.tenant_id]
                if not (usage[job.tenant_id] + job.required).fits(quota):
                    job.status = "QUOTA_EXCEEDED"
                    self.rejected[job.job_id] = "tenant quota exceeded"
                else:
                    job.status = "WAITING_CAPACITY"
                    self.rejected[job.job_id] = "global capacity exhausted"
        return list(self.admitted_order)

    def usage_by_tenant(self) -> dict[str, Resource]:
        usage: dict[str, Resource] = {tenant: Resource() for tenant in self.quotas}
        for job in self.jobs.values():
            if job.status == "RUNNING":
                usage[job.tenant_id] = usage[job.tenant_id] + job.required
        return usage
