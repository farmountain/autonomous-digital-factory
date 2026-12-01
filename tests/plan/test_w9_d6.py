"""W9-D6 — economic value, double-counting guard, reconciliation."""

from __future__ import annotations

import pytest

from adf.outcomes.finance import (
    Basis,
    EconomicValue,
    Kind,
    ValueComponent,
    reconcile,
)


def component(
    component_id: str, amount: float, kind: Kind, basis=Basis.ESTIMATED, evidence=""
):
    return ValueComponent(
        component_id=component_id,
        name=component_id,
        amount_usd=amount,
        kind=kind,
        basis=basis,
        evidence_ref=evidence,
    )


def test_totals_net_value_and_roi():
    value = EconomicValue()
    value.add(component("labour-saving", 1000, Kind.BENEFIT))
    value.add(component("license", 200, Kind.COST))
    assert value.total(Kind.BENEFIT) == 1000
    assert value.net_value == 800
    assert value.roi == 4.0


def test_reconciled_basis_requires_finance_evidence():
    with pytest.raises(ValueError, match="finance evidence"):
        component("x", 1, Kind.COST, Basis.RECONCILED)


def test_reconciliation_reports_variance_per_line():
    report = reconcile({"a": 100, "b": 50}, {"a": 90, "b": 55})
    assert report.total_variance == -5
    assert report.fully_reconciled is True
    assert report.lines[0].variance == -10


def test_unreconciled_lines_stay_visible_and_block_a_total():
    report = reconcile({"a": 100, "b": 50}, {"a": 90})
    assert report.lines[1].actual is None
    assert report.lines[1].variance is None
    assert report.total_variance is None
    assert report.fully_reconciled is False


def test_negative_double_counting_and_negative_amounts_are_rejected():
    value = EconomicValue()
    value.add(component("x", 10, Kind.BENEFIT))
    with pytest.raises(ValueError, match="already counted"):
        value.add(component("x", 10, Kind.BENEFIT))
    with pytest.raises(ValueError, match="cannot be negative"):
        component("y", -1, Kind.COST)
