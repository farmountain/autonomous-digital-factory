import pytest
from pydantic import ValidationError

from adf.planning.requirements import AcceptanceCriterion, Requirement


def build_criterion(**overrides) -> AcceptanceCriterion:
    fields = {
        "id": "AC-001",
        "given": "Authenticated employee",
        "when": "Submits a valid expense",
        "then": "API returns HTTP 201",
        "verification_method": "API integration test",
    }
    fields.update(overrides)
    return AcceptanceCriterion(**fields)


def test_requirement_has_acceptance_criteria():
    requirement = Requirement(
        id="REQ-001",
        description="Employees can submit expenses",
        priority="HIGH",
        acceptance_criteria=(build_criterion(),),
    )

    assert len(requirement.acceptance_criteria) >= 1


def test_requirement_requires_at_least_one_criterion():
    with pytest.raises(ValidationError):
        Requirement(
            id="REQ-001",
            description="Employees can submit expenses",
            priority="HIGH",
            acceptance_criteria=(),
        )


def test_requirement_description_minimum_length():
    with pytest.raises(ValidationError):
        Requirement(
            id="REQ-001",
            description="tiny",
            priority="HIGH",
            acceptance_criteria=(build_criterion(),),
        )


def test_acceptance_criterion_is_frozen_and_closed():
    criterion = build_criterion()

    with pytest.raises(ValidationError):
        criterion.then = "something else"

    with pytest.raises(ValidationError):
        build_criterion(owner="someone")


def test_acceptance_criterion_is_measurable_by_default():
    assert build_criterion().measurable is True
    assert build_criterion(measurable=False).measurable is False


def test_requirement_rejects_unknown_field():
    with pytest.raises(ValidationError):
        Requirement(
            id="REQ-001",
            description="Employees can submit expenses",
            priority="HIGH",
            acceptance_criteria=(build_criterion(),),
            owner="someone",
        )
