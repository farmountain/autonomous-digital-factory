"""Network simulation and digital-twin reality gap (W12-D5).

Monte Carlo simulation estimates cost, lateness and utilization. A strategy may
only be released when the simulated result is compared against observed history
and the gap is within tolerance; simulation alone is not evidence.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from adf.optimization.state import ProviderState


@dataclass(frozen=True)
class SimulationResult:
    runs: int
    mean_cost: float
    p95_cost: float
    late_rate: float
    utilization: float


def simulate(
    providers: list[ProviderState],
    demand: int,
    *,
    runs: int = 1000,
    seed: int = 7,
    traffic_probability: float = 0.1,
) -> SimulationResult:
    if runs < 1:
        raise ValueError("runs must be positive")
    if not providers:
        raise ValueError("no providers to simulate")
    rng = random.Random(seed)
    total_capacity = sum(provider.capacity for provider in providers) or 1
    costs: list[float] = []
    late = 0
    used = 0
    for _ in range(runs):
        cost = 0.0
        late_this_run = False
        for provider in providers:
            share = demand * (provider.capacity / total_capacity)
            traffic = 1.5 if rng.random() < traffic_probability else 1.0
            cost += share * provider.price
            if provider.sla_hours * traffic > provider.sla_hours:
                late_this_run = True
        costs.append(cost)
        late += 1 if late_this_run else 0
        used += min(demand, total_capacity)
    costs.sort()
    index = max(0, math.ceil(0.95 * runs) - 1)
    return SimulationResult(
        runs=runs,
        mean_cost=sum(costs) / runs,
        p95_cost=costs[index],
        late_rate=late / runs,
        utilization=used / (runs * total_capacity),
    )


@dataclass(frozen=True)
class RealityCheck:
    relative_gap: float
    release_allowed: bool
    reasons: tuple[str, ...]


def compare_to_reality(
    simulated: SimulationResult,
    *,
    observed_p95_cost: float,
    tolerance: float = 0.25,
) -> RealityCheck:
    if observed_p95_cost <= 0:
        return RealityCheck(1.0, False, ("observed cost is missing or zero",))
    gap = abs(simulated.p95_cost - observed_p95_cost) / observed_p95_cost
    reasons = () if gap <= tolerance else (f"simulation-reality gap {gap:.1%}",)
    return RealityCheck(gap, gap <= tolerance, reasons)
