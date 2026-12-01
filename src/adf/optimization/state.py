"""Network state model with provenance and quality flags (W12-D1).

Every estimate carries when it was observed and how confident it is. Stale or
missing observations are flagged; they are never silently treated as current.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ProviderState:
    provider_id: str
    price: float
    capacity: int
    sla_hours: float
    reliability: float
    observed_at: float
    confidence: float = 1.0

    def __post_init__(self) -> None:
        if self.price < 0 or self.capacity < 0 or self.sla_hours <= 0:
            raise ValueError("invalid provider state")
        if not 0.0 <= self.reliability <= 1.0 or not 0.0 <= self.confidence <= 1.0:
            raise ValueError("reliability and confidence must be within 0..1")


@dataclass
class NetworkState:
    snapshot_at: float
    demand: int
    providers: list[ProviderState] = field(default_factory=list)

    def available_capacity(self) -> int:
        return sum(provider.capacity for provider in self.providers)

    def concentration(self) -> float:
        total = self.available_capacity()
        if total == 0:
            return 1.0
        return sum((provider.capacity / total) ** 2 for provider in self.providers)

    def quality(self, *, max_age: float = 3600.0) -> tuple[str, ...]:
        issues: list[str] = []
        if not self.providers:
            issues.append("no provider observations")
        if self.demand > self.available_capacity():
            issues.append("demand exceeds observed capacity")
        for provider in self.providers:
            if self.snapshot_at - provider.observed_at > max_age:
                issues.append(f"stale observation: {provider.provider_id}")
            if provider.confidence < 0.5:
                issues.append(f"low confidence: {provider.provider_id}")
        return tuple(issues)

    def usable(self, *, max_age: float = 3600.0) -> bool:
        return not self.quality(max_age=max_age)
