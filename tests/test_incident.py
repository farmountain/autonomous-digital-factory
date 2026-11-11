"""Incident severity, containment and postmortem (Week 5 Day 6)."""

import pytest

from adf.incident.response import (
    Containment,
    ContainmentAction,
    Incident,
    Postmortem,
    Severity,
)


def test_secret_leak_is_sev1():
    incident = Incident("INC-1", "secret_leak", "token printed", "redaction-test")

    assert incident.severity is Severity.SEV1


def test_unknown_signal_defaults_to_sev3_not_sev4():
    assert Incident("INC-2", "something_new", "s", "watch").severity is Severity.SEV3


def test_containment_requires_authorization():
    with pytest.raises(ValueError, match="authorization"):
        ContainmentAction("revoke token", authorized_by="")


def test_containment_cannot_destroy_evidence():
    with pytest.raises(ValueError, match="forensic evidence"):
        ContainmentAction("delete logs", authorized_by="oncall", destroys_evidence=True)


def test_containment_apply_records_revocation():
    containment = Containment()
    containment.apply(ContainmentAction("revoke api-token", authorized_by="oncall"))

    report = containment.report()

    assert report["evidence_preserved"] is True
    assert report["revoked"] == ["revoke api-token"]


def test_containment_rejects_non_preserving_action_at_apply_time():
    containment = Containment()

    with pytest.raises(ValueError, match="preserve evidence"):
        containment.apply(
            ContainmentAction(
                "isolate worker", authorized_by="oncall", preserves_evidence=False
            )
        )


def test_postmortem_requires_cause_actions_and_owner():
    empty = Postmortem(
        incident_id="INC-1",
        severity="SEV-1",
        timeline=(),
        root_cause="",
        contributing_factors=(),
        affected_tenants=(),
        affected_workflows=(),
        corrective_actions=(),
        owner="",
    )

    report = empty.validate()

    assert report["complete"] is False
    assert "root cause missing" in report["problems"]
    assert "no owner" in report["problems"]


def test_complete_postmortem_validates():
    record = Postmortem(
        incident_id="INC-1",
        severity="SEV-1",
        timeline=("t0 detect", "t1 contain"),
        root_cause="secret written to log",
        contributing_factors=("redaction bypass",),
        affected_tenants=("acme",),
        affected_workflows=("R1",),
        corrective_actions=("add pattern test",),
        owner="security",
    )

    assert record.validate()["complete"] is True


def test_non_revocation_action_is_not_recorded_as_revoked():
    containment = Containment()
    containment.apply(ContainmentAction("isolate worker", authorized_by="oncall"))

    assert containment.report()["revoked"] == []
