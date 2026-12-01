"""W9-D2 — KPI ontology, five measurement elements, versioning."""

from __future__ import annotations

import pytest

from adf.outcomes.kpi import (
    KpiDefinition,
    KpiRegistry,
    check_kpi_compatibility,
)
from adf.outcomes.models import Direction


def kpi(**overrides) -> KpiDefinition:
    base = dict(
        kpi_id="invoice-cycle-time",
        version="1.0.0",
        definition="median hours from invoice receipt to ERP posting",
        formula="median(posted_at - received_at)",
        unit="hours",
        source="erp:invoice-events",
        window="MONTHLY",
        direction=Direction.DECREASE,
        owner="finance",
    )
    base.update(overrides)
    return KpiDefinition(**base)


def test_all_five_measurement_elements_are_required():
    registry = KpiRegistry()
    registry.add(kpi())
    stored = registry.get("invoice-cycle-time", "1.0.0")
    assert stored.definition and stored.formula and stored.unit
    assert stored.source and stored.window


def test_latest_version_is_resolved_by_semver():
    registry = KpiRegistry()
    registry.add(kpi())
    registry.add(kpi(version="1.2.0"))
    registry.add(kpi(version="1.10.0"))
    assert registry.latest("invoice-cycle-time").version == "1.10.0"


def test_compatible_change_keeps_semantics():
    newer = kpi(version="1.1.0", definition="same metric, clearer wording")
    assert check_kpi_compatibility(kpi(), newer).compatible is True


def test_negative_formula_unit_or_source_change_is_breaking():
    assert check_kpi_compatibility(kpi(), kpi(formula="mean(...)")).compatible is False
    assert check_kpi_compatibility(kpi(), kpi(unit="days")).compatible is False
    assert check_kpi_compatibility(kpi(), kpi(source="crm:events")).compatible is False


def test_negative_missing_element_duplicate_and_unknown_are_rejected():
    with pytest.raises(ValueError, match="missing required elements"):
        kpi(source="")
    registry = KpiRegistry()
    registry.add(kpi())
    with pytest.raises(ValueError, match="already registered"):
        registry.add(kpi())
    with pytest.raises(ValueError, match="unknown KPI"):
        registry.get("invoice-cycle-time", "9.9.9")
