"""KPI ontology with measurement semantics and versioning (W9-D2).

Every KPI carries the five elements that make it measurable: definition,
formula, unit, source and window. A formula, unit or source change is a new
measurement semantics and therefore incompatible with the previous version.
"""

from __future__ import annotations

from dataclasses import dataclass

from adf.outcomes.models import Direction

_REQUIRED = ("kpi_id", "definition", "formula", "unit", "source", "window", "owner")


@dataclass(frozen=True)
class KpiDefinition:
    kpi_id: str
    version: str
    definition: str
    formula: str
    unit: str
    source: str
    window: str
    direction: Direction
    owner: str

    def __post_init__(self) -> None:
        missing = [name for name in _REQUIRED if not getattr(self, name)]
        if missing:
            raise ValueError(f"KPI is missing required elements: {missing}")
        parts = self.version.split(".")
        if len(parts) != 3 or not all(part.isdigit() for part in parts):
            raise ValueError("KPI version must be MAJOR.MINOR.PATCH")
        if self.window not in {"PER_TRANSACTION", "DAILY", "WEEKLY", "MONTHLY"}:
            raise ValueError("unknown measurement window")

    @property
    def key(self) -> str:
        return f"{self.kpi_id}@{self.version}"


@dataclass(frozen=True)
class KpiCompatibility:
    compatible: bool
    breaking: tuple[str, ...]


def check_kpi_compatibility(old: KpiDefinition, new: KpiDefinition) -> KpiCompatibility:
    breaking: list[str] = []
    if old.kpi_id != new.kpi_id:
        breaking.append("kpi id changed")
    if old.formula != new.formula:
        breaking.append("formula changed")
    if old.unit != new.unit:
        breaking.append("unit changed")
    if old.source != new.source:
        breaking.append("source changed")
    if old.version.split(".")[0] != new.version.split(".")[0]:
        breaking.append("major version changed")
    return KpiCompatibility(not breaking, tuple(breaking))


class KpiRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, KpiDefinition] = {}

    def add(self, definition: KpiDefinition) -> None:
        if definition.key in self._definitions:
            raise ValueError(f"KPI {definition.key} already registered")
        self._definitions[definition.key] = definition

    def get(self, kpi_id: str, version: str) -> KpiDefinition:
        try:
            return self._definitions[f"{kpi_id}@{version}"]
        except KeyError as error:
            raise ValueError(f"unknown KPI {kpi_id}@{version}") from error

    def latest(self, kpi_id: str) -> KpiDefinition:
        candidates = [
            definition
            for definition in self._definitions.values()
            if definition.kpi_id == kpi_id
        ]
        if not candidates:
            raise ValueError(f"unknown KPI {kpi_id}")
        return max(
            candidates,
            key=lambda item: tuple(int(part) for part in item.version.split(".")),
        )
