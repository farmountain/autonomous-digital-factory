"""W9-D3 — measurement engine, distribution reporting, quality gate."""

from __future__ import annotations

from adf.outcomes.kpi import KpiDefinition
from adf.outcomes.measurement import measure, validate_samples
from adf.outcomes.models import Direction


def kpi() -> KpiDefinition:
    return KpiDefinition(
        kpi_id="invoice-cycle-time",
        version="1.0.0",
        definition="hours from receipt to posting",
        formula="posted_at - received_at",
        unit="hours",
        source="erp",
        window="MONTHLY",
        direction=Direction.DECREASE,
        owner="finance",
    )


def test_distribution_is_reported_not_just_a_mean():
    values = [float(10 + index % 10) for index in range(40)]
    result = measure(kpi(), values, evidence_refs=("ev-1",))
    assert result.n == 40
    assert result.median is not None and result.mean is not None
    assert result.p95 >= result.median
    assert result.ci95 is not None and result.ci95[0] <= result.mean <= result.ci95[1]
    assert result.conclusive is True


def test_small_sample_is_inconclusive_but_still_reported():
    result = measure(kpi(), [1.0, 2.0, 3.0], evidence_refs=("ev-1",))
    assert result.conclusive is False
    assert result.n == 3
    assert result.median == 2.0


def test_negative_empty_or_non_finite_samples_are_rejected():
    empty = measure(kpi(), [], evidence_refs=("ev-1",))
    assert empty.quality.ok is False
    assert "absence is not zero" in empty.quality.violations[0]
    assert empty.mean is None
    bad = validate_samples([1.0, float("nan")])
    assert bad.ok is False


def test_negative_missing_evidence_blocks_conclusiveness():
    values = [float(index) for index in range(40)]
    result = measure(kpi(), values, evidence_refs=())
    assert result.conclusive is False
