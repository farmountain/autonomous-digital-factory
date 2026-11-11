"""Inversion checklist: completeness and evidence quality are enforced."""

import json
from pathlib import Path

import pytest
import yaml

from adf.planning.inversion import (
    FailureModeCheck,
    InversionError,
    validate_failure_modes,
)

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "expense_management"


def load_checks() -> tuple[FailureModeCheck, ...]:
    data = yaml.safe_load((EXAMPLES / "failure_modes.yaml").read_text())
    return tuple(FailureModeCheck(**item) for item in data["checks"])


def requirements() -> set[str]:
    data = yaml.safe_load((EXAMPLES / "requirements.yaml").read_text())
    return {item["id"] for item in data["requirements"]}


def security_requirements() -> set[str]:
    criteria = {
        item["id"]: item
        for item in yaml.safe_load((EXAMPLES / "acceptance_criteria.yaml").read_text())[
            "criteria"
        ]
    }
    requirements_data = yaml.safe_load((EXAMPLES / "requirements.yaml").read_text())

    return {
        item["id"]
        for item in requirements_data["requirements"]
        if any(
            criteria[ac].get("security_critical")
            for ac in item["acceptance_criteria_ids"]
        )
    }


def replace_check(checks, check_id: str, **updates) -> tuple[FailureModeCheck, ...]:
    return tuple(
        check.model_copy(update=updates) if check.id == check_id else check
        for check in checks
    )


def test_all_requirements_are_covered():
    validate_failure_modes(load_checks(), requirements(), security_requirements())


def test_omitted_requirement_is_rejected():
    checks = tuple(
        check for check in load_checks() if check.requirement_id != "REQ-009"
    )

    with pytest.raises(InversionError, match="Requirements without"):
        validate_failure_modes(checks, requirements(), security_requirements())


def test_unknown_requirement_is_rejected():
    checks = load_checks() + (
        FailureModeCheck(
            id="FM-999",
            requirement_id="REQ-404",
            failure_scenario="A requirement that does not exist fails",
            consequence="Nothing real breaks",
            detection_method="None needed",
            verification_criterion="Not applicable",
            severity="LOW",
        ),
    )

    with pytest.raises(InversionError, match="unknown requirement"):
        validate_failure_modes(checks, requirements(), security_requirements())


def test_missing_detection_method_is_rejected():
    checks = replace_check(load_checks(), "FM-001", detection_method="  ")

    with pytest.raises(InversionError, match="empty detection_method"):
        validate_failure_modes(checks, requirements(), security_requirements())


def test_high_severity_without_mitigation_is_rejected():
    checks = replace_check(load_checks(), "FM-002", prevention_or_mitigation="")

    with pytest.raises(InversionError, match="without a mitigation"):
        validate_failure_modes(checks, requirements(), security_requirements())


def test_security_scenario_removal_is_rejected():
    checks = tuple(
        check for check in load_checks() if check.requirement_id != "REQ-003"
    )

    with pytest.raises(InversionError, match="Security requirements without"):
        validate_failure_modes(checks, requirements(), security_requirements())


def test_duplicate_check_id_is_rejected():
    checks = load_checks() + (load_checks()[0],)

    with pytest.raises(InversionError, match="Duplicate failure-mode id"):
        validate_failure_modes(checks, requirements(), security_requirements())


def test_valid_checklist_serializes_round_trip():
    checks = load_checks()
    payload = json.dumps([check.model_dump(mode="json") for check in checks])
    restored = tuple(FailureModeCheck(**item) for item in json.loads(payload))

    assert restored == checks
    assert all(check.verification_criterion for check in restored)
