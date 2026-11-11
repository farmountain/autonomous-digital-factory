"""Liveness and readiness with fail-closed dependency semantics.

Readiness is false when any critical dependency is unavailable *or unknown*:
unknown is not healthy, and a service that cannot see its state store is not
ready to accept work.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class HealthStatus(StrEnum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Dependency:
    name: str
    critical: bool = True


@dataclass
class HealthRegistry:
    dependencies: dict[str, Dependency] = field(default_factory=dict)
    statuses: dict[str, HealthStatus] = field(default_factory=dict)
    process_alive: bool = True

    def register(self, name: str, *, critical: bool = True) -> None:
        self.dependencies[name] = Dependency(name, critical)
        self.statuses.setdefault(name, HealthStatus.UNKNOWN)

    def record(self, name: str, status: HealthStatus) -> None:
        if name not in self.dependencies:
            raise KeyError(f"unknown dependency: {name}")
        self.statuses[name] = status

    def snapshot(self) -> dict:
        return {
            "dependencies": {
                name: self.statuses.get(name, HealthStatus.UNKNOWN).value
                for name in sorted(self.dependencies)
            },
            "live": self.live,
            "ready": self.ready(),
            "blocking": self.blocking(),
        }

    @property
    def live(self) -> bool:
        """Liveness is about the process, not about dependencies."""

        return self.process_alive

    def blocking(self) -> list[str]:
        return [
            name
            for name, dependency in sorted(self.dependencies.items())
            if dependency.critical
            and self.statuses.get(name, HealthStatus.UNKNOWN)
            is not HealthStatus.HEALTHY
        ]

    def ready(self) -> bool:
        if not self.process_alive:
            return False
        return not self.blocking()
