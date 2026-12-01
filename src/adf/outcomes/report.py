"""Business outcome report assembly for the W9 capstone (W9-D7).

The report is fail-closed: it is ACCEPTED only when the measurement is
conclusive, the outcome is accepted, the event chain verifies, attribution is
explicit about its claim level, and the financials are fully reconciled. Each
missing or weak section becomes a reason, never a silent pass.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from adf.outcomes.attribution import AttributionResult, ClaimLevel
from adf.outcomes.events import BusinessEventLedger
from adf.outcomes.finance import EconomicValue
from adf.outcomes.kpi import KpiDefinition
from adf.outcomes.measurement import MeasurementResult
from adf.outcomes.models import OutcomeContract, OutcomeResult


@dataclass
class OutcomeReport:
    kpi: KpiDefinition
    contract: OutcomeContract
    measurement: MeasurementResult
    outcome: OutcomeResult
    ledger: BusinessEventLedger | None = None
    attribution: AttributionResult | None = None
    economics: EconomicValue | None = None
    limitations: list[str] = field(default_factory=list)

    def build(self) -> dict:
        reasons: list[str] = []
        if not self.measurement.conclusive:
            reasons.append("measurement is not conclusive")
        if not self.outcome.accepted:
            reasons.append(f"outcome status is {self.outcome.status.value}")
        if self.ledger is None:
            reasons.append("business event ledger is missing")
        elif not self.ledger.verify():
            reasons.append("business event chain does not verify")
        if self.attribution is None:
            reasons.append("attribution is missing")
        elif (
            self.attribution.claim_level is ClaimLevel.CAUSAL
            and not self.attribution.acceptable
        ):
            reasons.append("causal attribution is not acceptable")
        if self.economics is None:
            reasons.append("economic value is missing")
        elif not self.economics.fully_reconciled:
            reasons.append("economic value is not fully reconciled")
        return {
            "accepted": not reasons,
            "reasons": reasons,
            "kpi": {
                "id": self.kpi.kpi_id,
                "version": self.kpi.version,
                "unit": self.kpi.unit,
                "formula": self.kpi.formula,
            },
            "measurement": self.measurement.as_dict(),
            "outcome": {
                "status": self.outcome.status.value,
                "effect": self.outcome.effect,
                "reasons": list(self.outcome.reasons),
            },
            "attribution": (
                {
                    "method": self.attribution.method,
                    "effect": self.attribution.effect,
                    "claim_level": self.attribution.claim_level.value,
                    "assumptions": list(self.attribution.assumptions),
                }
                if self.attribution
                else None
            ),
            "economics": (
                {
                    "net_value": self.economics.net_value,
                    "roi": self.economics.roi,
                    "reconciled": self.economics.fully_reconciled,
                }
                if self.economics
                else None
            ),
            "event_head": self.ledger.head if self.ledger else None,
            "limitations": list(self.limitations),
        }

    def markdown(self) -> str:
        report = self.build()
        reasons = [f"- {reason}" for reason in report["reasons"]] or ["- none"]
        limitations = [f"- {item}" for item in report["limitations"]] or ["- none"]
        attribution = (
            report["attribution"]["claim_level"] if report["attribution"] else "MISSING"
        )
        net_value = (
            report["economics"]["net_value"] if report["economics"] else "MISSING"
        )
        lines = [
            f"# Outcome report — {self.kpi.kpi_id}",
            "",
            f"Status: {'ACCEPTED' if report['accepted'] else 'REJECTED'}",
            f"Measurement: n={self.measurement.n}, median={self.measurement.median}",
            f"Attribution: {attribution}",
            f"Net value: {net_value}",
            "",
            "## Reasons",
            *reasons,
            "",
            "## Limitations",
            *limitations,
            "",
        ]
        return "\n".join(lines)
