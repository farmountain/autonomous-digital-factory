"""STRIDE threat model with a control and a test required per threat.

A threat entry without a control and a test reference is documentation, not a
control. `validate()` rejects it, and coverage is reported per STRIDE category
so a missing category is visible.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import yaml


class Stride(StrEnum):
    SPOOFING = "SPOOFING"
    TAMPERING = "TAMPERING"
    REPUDIATION = "REPUDIATION"
    INFORMATION_DISCLOSURE = "INFORMATION_DISCLOSURE"
    DENIAL_OF_SERVICE = "DENIAL_OF_SERVICE"
    ELEVATION_OF_PRIVILEGE = "ELEVATION_OF_PRIVILEGE"


@dataclass(frozen=True)
class Threat:
    id: str
    plane: str
    category: Stride
    scenario: str
    control: str
    test_ref: str

    def __post_init__(self) -> None:
        if not all([self.id, self.plane, self.scenario, self.control]):
            raise ValueError(f"threat {self.id or '?'} is incomplete.")


@dataclass(frozen=True)
class ThreatModel:
    threats: tuple[Threat, ...]

    def validate(self) -> dict:
        missing = [
            c.value for c in Stride if not any(t.category is c for t in self.threats)
        ]
        uncovered = [t.id for t in self.threats if not t.control or not t.test_ref]
        return {
            "threats": len(self.threats),
            "missing_categories": missing,
            "uncovered_threats": uncovered,
            "complete": not missing and not uncovered,
        }

    def by_plane(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for threat in self.threats:
            counts[threat.plane] = counts.get(threat.plane, 0) + 1
        return dict(sorted(counts.items()))


def load_threat_model(path: str | Path) -> ThreatModel:
    payload = yaml.safe_load(Path(path).read_text())
    threats = tuple(
        Threat(
            id=entry["id"],
            plane=entry["plane"],
            category=Stride(entry["category"]),
            scenario=entry["scenario"],
            control=entry["control"],
            test_ref=entry["test"],
        )
        for entry in payload.get("threats", [])
    )
    model = ThreatModel(threats)
    result = model.validate()
    if not result["complete"]:
        raise ValueError(f"incomplete threat model: {result}")
    return model
