"""W9-D7 — end-to-end outcome report capstone."""

from __future__ import annotations

from adf.outcomes.attribution import difference_in_differences
from adf.outcomes.events import BusinessEvent, BusinessEventLedger
from adf.outcomes.finance import Basis, EconomicValue, Kind, ValueComponent
from adf.outcomes.kpi import KpiDefinition
from adf.outcomes.measurement import measure
from adf.outcomes.models import Direction, OutcomeContract, assess
from adf.outcomes.report import OutcomeReport


def kpi() -> KpiDefinition:
    return KpiDefinition(
        kpi_id="invoice-cycle-time",
        version="1.0.0",
        definition="hours from receipt to posting",
        formula="median(posted_at - received_at)",
        unit="hours",
        source="erp:invoice-events",
        window="MONTHLY",
        direction=Direction.DECREASE,
        owner="finance",
    )


def contract() -> OutcomeContract:
    return OutcomeContract(
        contract_id="oc-1",
        kpi_id="invoice-cycle-time",
        unit="hours",
        direction=Direction.DECREASE,
        baseline=48.0,
        target=24.0,
        minimum_effect=8.0,
        window_start="2026-01-01T00:00:00+00:00",
        window_end="2026-03-01T00:00:00+00:00",
        measurement_source="erp:invoice-events",
    )


def ledger() -> BusinessEventLedger:
    ledger_instance = BusinessEventLedger()
    for index in range(3):
        ledger_instance.append(
            BusinessEvent(
                event_id=f"e{index}",
                tenant_id="tenant-a",
                event_type="invoice.posted",
                subject_id=f"invoice-{index}",
                occurred_at="2026-02-01T00:00:00+00:00",
                source="erp-connector",
                payload={"hours": 30},
                evidence_ref=f"erp:req-{index}",
            )
        )
    return ledger_instance


def economics() -> EconomicValue:
    value = EconomicValue()
    value.add(
        ValueComponent(
            "labour-saving", "AP labour", 1000, Kind.BENEFIT, Basis.RECONCILED, "fin:1"
        )
    )
    value.add(
        ValueComponent(
            "platform", "Platform", 200, Kind.COST, Basis.RECONCILED, "fin:2"
        )
    )
    return value


def report(**overrides) -> OutcomeReport:
    samples = [float(30 + index % 5) for index in range(40)]
    base = dict(
        kpi=kpi(),
        contract=contract(),
        measurement=measure(kpi(), samples, evidence_refs=("ev-1",)),
        outcome=assess(contract(), 30.0, evidence_refs=("ev-1",)),
        ledger=ledger(),
        attribution=difference_in_differences(48, 30, 46, 44),
        economics=economics(),
        limitations=["synthetic pilot data; no external ERP"],
    )
    base.update(overrides)
    return OutcomeReport(**base)


def test_complete_report_is_accepted_and_renders():
    built = report()
    result = built.build()
    assert result["accepted"] is True, result["reasons"]
    text = built.markdown()
    assert "ACCEPTED" in text
    assert "synthetic pilot data" in text


def test_negative_missing_evidence_and_sections_fail_closed():
    incomplete = OutcomeReport(
        kpi=kpi(),
        contract=contract(),
        measurement=measure(kpi(), [1.0], evidence_refs=()),
        outcome=assess(contract(), None, evidence_refs=()),
    )
    result = incomplete.build()
    assert result["accepted"] is False
    assert any("conclusive" in reason for reason in result["reasons"])
    assert any("ledger" in reason for reason in result["reasons"])


def test_negative_broken_chain_or_unreconciled_finance_is_rejected():
    broken = ledger()
    broken._entries[0].event.payload["hours"] = 1
    result = report(ledger=broken).build()
    assert result["accepted"] is False
    assert any("chain" in reason for reason in result["reasons"])

    estimated = EconomicValue()
    estimated.add(ValueComponent("x", "X", 10, Kind.BENEFIT, Basis.ESTIMATED))
    unreconciled = report(economics=estimated).build()
    assert unreconciled["accepted"] is False
    assert any("reconciled" in reason for reason in unreconciled["reasons"])
