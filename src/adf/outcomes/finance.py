"""Economic value and financial reconciliation (W9-D6).

Value components are typed (benefit/cost) and labelled estimated or reconciled.
The same component cannot be counted twice, and reconciliation reports variance
per component while keeping unreconciled items visible rather than zero.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Kind(StrEnum):
    BENEFIT = "BENEFIT"
    COST = "COST"


class Basis(StrEnum):
    ESTIMATED = "ESTIMATED"
    RECONCILED = "RECONCILED"


@dataclass(frozen=True)
class ValueComponent:
    component_id: str
    name: str
    amount_usd: float
    kind: Kind
    basis: Basis
    evidence_ref: str = ""

    def __post_init__(self) -> None:
        if not self.component_id or not self.name:
            raise ValueError("component requires id and name")
        if self.amount_usd < 0:
            raise ValueError("amount cannot be negative")
        if self.basis is Basis.RECONCILED and not self.evidence_ref:
            raise ValueError("reconciled components require finance evidence")


@dataclass
class EconomicValue:
    components: list[ValueComponent] = field(default_factory=list)

    def add(self, component: ValueComponent) -> None:
        if any(item.component_id == component.component_id for item in self.components):
            raise ValueError(f"component {component.component_id} already counted")
        self.components.append(component)

    def total(self, kind: Kind, basis: Basis | None = None) -> float:
        return sum(
            item.amount_usd
            for item in self.components
            if item.kind is kind and (basis is None or item.basis is basis)
        )

    @property
    def net_value(self) -> float:
        return self.total(Kind.BENEFIT) - self.total(Kind.COST)

    @property
    def roi(self) -> float | None:
        cost = self.total(Kind.COST)
        if cost == 0:
            return None
        return (self.total(Kind.BENEFIT) - cost) / cost

    @property
    def fully_reconciled(self) -> bool:
        return bool(self.components) and all(
            item.basis is Basis.RECONCILED for item in self.components
        )


@dataclass(frozen=True)
class ReconciliationLine:
    component_id: str
    estimated: float | None
    actual: float | None
    variance: float | None

    @property
    def reconciled(self) -> bool:
        return self.estimated is not None and self.actual is not None


@dataclass(frozen=True)
class ReconciliationReport:
    lines: tuple[ReconciliationLine, ...]
    total_variance: float | None

    @property
    def fully_reconciled(self) -> bool:
        return bool(self.lines) and all(line.reconciled for line in self.lines)

    def as_dict(self) -> dict:
        return {
            "lines": [
                {
                    "component_id": line.component_id,
                    "estimated": line.estimated,
                    "actual": line.actual,
                    "variance": line.variance,
                }
                for line in self.lines
            ],
            "total_variance": self.total_variance,
            "fully_reconciled": self.fully_reconciled,
        }


def reconcile(
    estimated: dict[str, float], actual: dict[str, float]
) -> ReconciliationReport:
    keys = sorted(set(estimated) | set(actual))
    lines: list[ReconciliationLine] = []
    for key in keys:
        est = estimated.get(key)
        act = actual.get(key)
        variance = (act - est) if est is not None and act is not None else None
        lines.append(ReconciliationLine(key, est, act, variance))
    total = (
        sum(line.variance for line in lines if line.variance is not None)
        if all(line.reconciled for line in lines) and lines
        else None
    )
    return ReconciliationReport(tuple(lines), total)
