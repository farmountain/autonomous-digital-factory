"""Tenant cost attribution and failure isolation (W7-D6).

Usage events are idempotent and attributed to tenant/project/workflow/task/
agent/provider. Estimated cost is never presented as reconciled billing. A
tenant's failing worker opens only that tenant's breaker; other tenants keep
running.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class UsageEvent:
    event_id: str
    tenant_id: str
    project_id: str
    workflow_id: str
    task_id: str
    agent_id: str
    provider: str
    estimated_usd: float | None
    reconciled_usd: float | None = None

    def __post_init__(self) -> None:
        required = (
            self.event_id,
            self.tenant_id,
            self.project_id,
            self.workflow_id,
            self.task_id,
            self.agent_id,
            self.provider,
        )
        if not all(required):
            raise ValueError("usage event is missing a required attribution field")
        for value in (self.estimated_usd, self.reconciled_usd):
            if value is not None and value < 0:
                raise ValueError("cost cannot be negative")


@dataclass
class UsageLedger:
    events: dict[str, UsageEvent] = field(default_factory=dict)

    def add(self, event: UsageEvent) -> bool:
        if event.event_id in self.events:
            return False
        self.events[event.event_id] = event
        return True

    def totals(self, tenant_id: str | None = None) -> dict:
        selected = [
            event
            for event in self.events.values()
            if tenant_id is None or event.tenant_id == tenant_id
        ]
        estimated = [e.estimated_usd for e in selected if e.estimated_usd is not None]
        reconciled = [
            e.reconciled_usd for e in selected if e.reconciled_usd is not None
        ]
        return {
            "events": len(selected),
            "estimated_usd": sum(estimated) if estimated else None,
            "reconciled_usd": sum(reconciled) if reconciled else None,
            "reconciled": bool(reconciled) and len(reconciled) == len(selected),
            "gap_usd": (
                (sum(estimated) - sum(reconciled))
                if estimated and len(reconciled) == len(selected)
                else None
            ),
        }

    def by_tenant(self) -> dict[str, dict]:
        return {
            tenant: self.totals(tenant)
            for tenant in sorted({event.tenant_id for event in self.events.values()})
        }

    def by_project(self, tenant_id: str) -> dict[str, dict]:
        result: dict[str, dict] = {}
        for project in sorted(
            {
                event.project_id
                for event in self.events.values()
                if event.tenant_id == tenant_id
            }
        ):
            events = [
                event
                for event in self.events.values()
                if event.tenant_id == tenant_id and event.project_id == project
            ]
            estimated = [e.estimated_usd for e in events if e.estimated_usd is not None]
            result[project] = {
                "events": len(events),
                "estimated_usd": sum(estimated) if estimated else None,
            }
        return result


class BreakerOpen(RuntimeError):
    pass


@dataclass
class _Breaker:
    threshold: int
    failures: int = 0
    open: bool = False
    successes: int = 0


@dataclass
class FailureIsolator:
    threshold: int = 3
    _breakers: dict[str, _Breaker] = field(default_factory=dict)

    def _breaker(self, tenant_id: str) -> _Breaker:
        if not tenant_id:
            raise ValueError("tenant id is required")
        return self._breakers.setdefault(tenant_id, _Breaker(self.threshold))

    def record_success(self, tenant_id: str) -> None:
        breaker = self._breaker(tenant_id)
        breaker.successes += 1
        breaker.failures = 0
        breaker.open = False

    def record_failure(self, tenant_id: str) -> None:
        breaker = self._breaker(tenant_id)
        breaker.failures += 1
        if breaker.failures >= breaker.threshold:
            breaker.open = True

    def allow(self, tenant_id: str) -> bool:
        return not self._breaker(tenant_id).open

    def require(self, tenant_id: str) -> None:
        if not self.allow(tenant_id):
            raise BreakerOpen(f"breaker open for {tenant_id}")

    def state(self) -> dict[str, str]:
        return {
            tenant: ("OPEN" if breaker.open else "CLOSED")
            for tenant, breaker in sorted(self._breakers.items())
        }
