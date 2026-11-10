import pytest
from pydantic import ValidationError

from adf.planning.assumptions import (
    Assumption,
    AssumptionStatus,
    verification_priority,
)


def test_assumption_defaults_to_unverified():
    assumption = Assumption(
        id="ASM-001",
        statement="Existing authentication service is reusable",
        probability=0.5,
    )

    assert assumption.status is AssumptionStatus.UNVERIFIED
    assert assumption.evidence_refs == ()


def test_assumption_statement_has_a_minimum_length():
    with pytest.raises(ValidationError):
        Assumption(id="ASM-001", statement="tiny", probability=0.5)


def test_probability_is_bounded():
    with pytest.raises(ValidationError):
        Assumption(id="ASM-001", statement="Something plausible", probability=1.5)


def test_confirmed_requires_a_reference_to_evidence():
    assumption = Assumption(
        id="ASM-001",
        statement="Existing authentication service is reusable",
        probability=0.5,
        status=AssumptionStatus.CONFIRMED,
        evidence_refs=("docs/auth-audit.md",),
    )

    assert assumption.status is AssumptionStatus.CONFIRMED
    assert assumption.evidence_refs == ("docs/auth-audit.md",)


def test_confirmed_without_evidence_is_rejected():
    with pytest.raises(ValidationError, match="evidence"):
        Assumption(
            id="ASM-001",
            statement="Existing authentication service is reusable",
            probability=0.5,
            status=AssumptionStatus.CONFIRMED,
        )


def test_verification_priority_matches_the_worked_example():
    # impact * uncertainty / verification_cost, uncertainty = 1 - |2p - 1|
    assert verification_priority(0.9, 0.5, 0.1) == pytest.approx(9.0)
    assert verification_priority(0.8, 0.95, 0.1) == pytest.approx(0.8)
    assert verification_priority(0.1, 0.5, 0.2) == pytest.approx(0.5)


def test_priority_is_highest_at_maximum_uncertainty():
    certain = verification_priority(0.9, 1.0, 0.1)
    uncertain = verification_priority(0.9, 0.5, 0.1)

    assert uncertain > certain


@pytest.mark.parametrize("bad", [0, -1])
def test_verification_priority_rejects_non_positive_cost(bad):
    with pytest.raises(ValueError, match="Verification cost"):
        verification_priority(0.9, 0.5, bad)


def test_verification_priority_rejects_out_of_range_inputs():
    with pytest.raises(ValueError):
        verification_priority(1.5, 0.5, 0.1)

    with pytest.raises(ValueError):
        verification_priority(0.9, 1.5, 0.1)
