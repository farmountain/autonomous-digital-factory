"""SLIs and SLOs with explicit eligibility, windows and exclusions.

An SLI is only meaningful when its numerator, denominator, window and exclusion
rules are stated. A ratio without a denominator is reported as `None`, never as
1.0: missing data is not perfect availability.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class SLISpec:
    name: str
    description: str
    numerator: str
    denominator: str
    window_seconds: int
    exclusions: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.name or not self.numerator or not self.denominator:
            raise ValueError("name, numerator and denominator are required.")
        if self.window_seconds <= 0:
            raise ValueError("window_seconds must be positive.")


@dataclass(frozen=True)
class Measurement:
    """Raw counts for one window. Excluded events never enter numerator or
    denominator, and an exclusion larger than the sample is rejected."""

    good: int
    total: int
    excluded: int = 0

    def __post_init__(self) -> None:
        if self.good < 0 or self.total < 0 or self.excluded < 0:
            raise ValueError("counts must be non-negative.")
        if self.good > self.total:
            raise ValueError("good events cannot exceed total events.")
        if self.excluded > self.total:
            raise ValueError("excluded events cannot exceed total events.")

    @property
    def eligible(self) -> int:
        return self.total - self.excluded

    @property
    def ratio(self) -> float | None:
        if self.eligible == 0:
            return None
        return self.good / self.eligible


@dataclass(frozen=True)
class SLO:
    sli: SLISpec
    target: float

    def __post_init__(self) -> None:
        if not 0.0 < self.target <= 1.0:
            raise ValueError("target must be within (0, 1].")

    def evaluate(self, measurement: Measurement) -> dict[str, Any]:
        ratio = measurement.ratio
        return {
            "sli": self.sli.name,
            "target": self.target,
            "ratio": ratio,
            "eligible": measurement.eligible,
            "excluded": measurement.excluded,
            "met": None if ratio is None else ratio >= self.target,
            "insufficient_data": ratio is None,
        }


@dataclass(frozen=True)
class SLORegistry:
    slos: dict[str, SLO] = field(default_factory=dict)

    def add(self, slo: SLO) -> SLORegistry:
        if slo.sli.name in self.slos:
            raise ValueError(f"duplicate SLI: {slo.sli.name}")
        return SLORegistry({**self.slos, slo.sli.name: slo})

    def evaluate(self, measurements: dict[str, Measurement]) -> dict[str, Any]:
        missing = sorted(set(self.slos) - set(measurements))
        return {
            "results": {
                name: self.slos[name].evaluate(measurement)
                for name, measurement in measurements.items()
                if name in self.slos
            },
            "missing_measurements": missing,
            "all_met": bool(measurements)
            and not missing
            and all(
                self.slos[name].evaluate(measurement)["met"]
                for name, measurement in measurements.items()
                if name in self.slos
            ),
        }


def load_slo_config(path: str | Path) -> SLORegistry:
    """Load SLI/SLO definitions from YAML. Invalid config raises, never defaults."""

    payload = yaml.safe_load(Path(path).read_text())
    registry = SLORegistry()

    for entry in payload.get("slis", []):
        spec = SLISpec(
            name=entry["name"],
            description=entry.get("description", ""),
            numerator=entry["numerator"],
            denominator=entry["denominator"],
            window_seconds=int(entry["window_seconds"]),
            exclusions=tuple(entry.get("exclusions", ())),
        )
        registry = registry.add(SLO(spec, float(entry["target"])))

    if not registry.slos:
        raise ValueError("config defines no SLIs.")

    return registry
