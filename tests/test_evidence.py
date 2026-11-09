import uuid

import pytest
from pydantic import ValidationError

from adf.models.evidence import Evidence, EvidenceResult, EvidenceType


def build_evidence(**overrides) -> Evidence:

    fields = {
        "subject_id": uuid.uuid4(),
        "evidence_type": EvidenceType.UNIT_TEST,
        "result": EvidenceResult.PASS,
        "executor": "pytest",
    }
    fields.update(overrides)

    return Evidence(**fields)


def test_create_evidence():

    subject = uuid.uuid4()

    evidence = build_evidence(subject_id=subject)

    assert evidence.subject_id == subject
    assert evidence.result == EvidenceResult.PASS
    assert evidence.integrity_hash is None
    assert evidence.report_uri is None


def test_evidence_requires_a_subject():

    with pytest.raises(ValidationError):
        Evidence(
            evidence_type=EvidenceType.UNIT_TEST,
            result=EvidenceResult.PASS,
            executor="pytest",
        )


def test_evidence_requires_an_executor():

    with pytest.raises(ValidationError):
        build_evidence(executor="")


def test_evidence_rejects_unknown_result():

    with pytest.raises(ValidationError):
        build_evidence(result="MAYBE")


def test_evidence_rejects_unknown_type():

    with pytest.raises(ValidationError):
        build_evidence(evidence_type="VIBES")


def test_evidence_is_immutable():

    evidence = build_evidence()

    with pytest.raises(ValidationError):
        evidence.result = EvidenceResult.FAIL


def test_evidence_rejects_unknown_fields():

    with pytest.raises(ValidationError):
        build_evidence(confidence="very")


def test_evidence_covers_verification_kinds():

    assert {item.value for item in EvidenceType} == {
        "UNIT_TEST",
        "INTEGRATION_TEST",
        "STATIC_ANALYSIS",
        "SECURITY_SCAN",
        "MANUAL_REVIEW",
        "BUILD_RESULT",
    }
