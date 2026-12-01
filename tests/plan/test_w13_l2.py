"""W13-L2 — failure ontology completeness."""

from __future__ import annotations

import pytest

from adf.cec.ontology import FailureMode, coverage, taxonomy


def test_taxonomy_has_sixteen_unique_modes_with_full_chain():
    modes = taxonomy()
    assert len(modes) == 16
    assert len({mode.failure_id for mode in modes}) == 16
    for mode in modes:
        assert mode.detection and mode.prevention and mode.evidence
        assert mode.remediation and mode.regression


def test_coverage_reports_observed_modes():
    result = coverage({"F01", "F02", "F99"})
    assert result == {"total": 16.0, "covered": 2.0, "ratio": 2 / 16}


def test_negative_mode_without_a_chain_element_is_rejected():
    with pytest.raises(ValueError, match="missing chain"):
        FailureMode("F99", "Custom", "", "p", "e", "r", "g")
