"""Outcome measurement engine (W9-D3).

Reports a distribution, not a single average: n, mean, median, p95, spread and a
normal-approximation interval. A sample below the minimum size is INCONCLUSIVE,
and an absent measurement is never treated as zero.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass

from adf.outcomes.kpi import KpiDefinition

MIN_SAMPLE = 30


@dataclass(frozen=True)
class MeasurementQuality:
    n: int
    violations: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.violations


@dataclass(frozen=True)
class MeasurementResult:
    kpi_id: str
    version: str
    unit: str
    n: int
    mean: float | None
    median: float | None
    p95: float | None
    stdev: float | None
    ci95: tuple[float, float] | None
    quality: MeasurementQuality
    evidence_refs: tuple[str, ...]
    conclusive: bool

    def as_dict(self) -> dict:
        return {
            "kpi_id": self.kpi_id,
            "version": self.version,
            "unit": self.unit,
            "n": self.n,
            "mean": self.mean,
            "median": self.median,
            "p95": self.p95,
            "stdev": self.stdev,
            "ci95": list(self.ci95) if self.ci95 else None,
            "quality": {
                "ok": self.quality.ok,
                "violations": list(self.quality.violations),
            },
            "evidence_refs": list(self.evidence_refs),
            "conclusive": self.conclusive,
        }


def validate_samples(values: list[float]) -> MeasurementQuality:
    violations: list[str] = []
    if not values:
        violations.append("no samples; absence is not zero")
    if any(not math.isfinite(value) for value in values):
        violations.append("non-finite sample present")
    return MeasurementQuality(n=len(values), violations=tuple(violations))


def _percentile(sorted_values: list[float], fraction: float) -> float:
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = fraction * (len(sorted_values) - 1)
    lower = int(math.floor(position))
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = position - lower
    return sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight


def measure(
    kpi: KpiDefinition,
    values: list[float],
    *,
    evidence_refs: tuple[str, ...],
    minimum_sample: int = MIN_SAMPLE,
) -> MeasurementResult:
    quality = validate_samples(values)
    if not quality.ok:
        return MeasurementResult(
            kpi.kpi_id,
            kpi.version,
            kpi.unit,
            quality.n,
            None,
            None,
            None,
            None,
            None,
            quality,
            evidence_refs,
            False,
        )
    ordered = sorted(values)
    mean = statistics.fmean(values)
    stdev = statistics.stdev(values) if len(values) > 1 else 0.0
    standard_error = stdev / math.sqrt(len(values))
    ci95 = (mean - 1.96 * standard_error, mean + 1.96 * standard_error)
    conclusive = len(values) >= minimum_sample and bool(evidence_refs)
    return MeasurementResult(
        kpi_id=kpi.kpi_id,
        version=kpi.version,
        unit=kpi.unit,
        n=len(values),
        mean=mean,
        median=statistics.median(values),
        p95=_percentile(ordered, 0.95),
        stdev=stdev,
        ci95=ci95,
        quality=quality,
        evidence_refs=evidence_refs,
        conclusive=conclusive,
    )
