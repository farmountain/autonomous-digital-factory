"""Authorization: authenticated, scoped, revocable (W4-V4 workstream B)."""

from datetime import UTC, datetime, timedelta

from adf.control.authorization import authorization_token, authorize
from adf.control.graph import approval_for
from adf.control.identity import (
    ApprovalEvidence,
    ApprovalPolicy,
    LocalTestAuthenticator,
)
from adf.control.revocation import RevocationStore
from adf.control.state import Phase

RUN = "RUN-1"
PLAN_DIGEST = "a" * 64
SPEC_DIGEST = "b" * 64

AUTH = LocalTestAuthenticator()
POLICY = ApprovalPolicy()
REVOCATION = RevocationStore()


def evidence(**overrides) -> ApprovalEvidence:
    base = approval_for(
        RUN, PLAN_DIGEST, SPEC_DIGEST, authenticator=AUTH, approval_id="APR-1"
    )
    return base.model_copy(update=overrides)


def decide(
    record,
    spec=SPEC_DIGEST,
    plan=PLAN_DIGEST,
    run=RUN,
    auth=AUTH,
    policy=POLICY,
    rev=REVOCATION,
    now=None,
):
    return authorize(
        phase=Phase.VERIFIED.value,
        run_id=run,
        plan_digest=plan,
        specification_digest=spec,
        evidence=record.model_dump(mode="json") if record else None,
        authenticator=auth,
        policy=policy,
        revocation=rev,
        now=now,
    )


def resign(record: ApprovalEvidence, **updates) -> ApprovalEvidence:
    """Change a field and re-sign with the same fixture authority."""
    changed = record.model_copy(update=updates)
    return changed.model_copy(
        update={"authentication_context": AUTH.context_for(changed)}
    )


def test_signed_matching_approval_is_authorized():
    record = evidence()
    decision = decide(record)

    assert decision.authorized is True
    assert decision.subject == "ops-lead"
    assert decision.token == authorization_token(record, "ops-lead")


def test_no_evidence_is_refused():
    decision = decide(None)

    assert decision.authorized is False
    assert "does not authorize execution" in decision.reason


def test_unconfigured_authorization_fails_closed():
    decision = decide(evidence(), auth=None)

    assert decision.authorized is False
    assert "not configured" in decision.reason


def test_tampered_signature_is_refused():
    decision = decide(evidence(approver_subject="finance-lead"))

    assert decision.authorized is False
    assert "Authentication failed" in decision.reason


def test_unknown_principal_is_refused():
    stranger = LocalTestAuthenticator(trusted_subjects=("ops-lead",))
    forged = approval_for(
        RUN, PLAN_DIGEST, SPEC_DIGEST, authenticator=stranger, approver="mallory"
    )

    decision = decide(forged)

    assert decision.authorized is False
    assert "Authentication failed" in decision.reason


def test_untrusted_issuer_is_refused():
    rogue = LocalTestAuthenticator(issuer="rogue-idp")
    forged = approval_for(RUN, PLAN_DIGEST, SPEC_DIGEST, authenticator=rogue)

    assert decide(forged).authorized is False


def test_wrong_run_plan_and_specification_are_refused():
    record = evidence()

    assert decide(record, run="RUN-2").authorized is False
    assert decide(record, plan="c" * 64).authorized is False
    assert decide(record, spec="d" * 64).authorized is False


def test_scope_and_policy_version_are_enforced():
    record = evidence()

    narrow = resign(record, approval_scope="execute:single-task")

    assert decide(narrow).authorized is False

    stale = resign(record, policy_version="policy-2025-01")

    assert decide(stale).authorized is False


def test_expired_approval_is_refused():
    now = datetime.now(UTC)
    expired = resign(evidence(), expires_at=(now - timedelta(minutes=1)).isoformat())

    decision = decide(expired, now=now)

    assert decision.authorized is False
    assert "expired" in decision.reason


def test_revoked_approval_is_refused():
    record = evidence()
    REVOCATION.revoke(record.approval_id, "changed mind")

    decision = decide(record)

    assert decision.authorized is False
    assert "revoked" in decision.reason


def test_revocation_unavailable_fails_closed():
    store = RevocationStore()
    store.make_unavailable()

    decision = decide(evidence(), rev=store)

    assert decision.authorized is False
    assert "failing closed" in decision.reason


def test_non_approved_decision_is_refused():
    denied = resign(evidence(), decision="DENIED")

    decision = decide(denied)

    assert decision.authorized is False
    assert "not APPROVED" in decision.reason


def test_rejected_phase_cannot_be_authorized():
    decision = authorize(
        phase=Phase.REJECTED.value,
        run_id=RUN,
        plan_digest=PLAN_DIGEST,
        specification_digest=SPEC_DIGEST,
        evidence=evidence().model_dump(mode="json"),
        authenticator=AUTH,
        policy=POLICY,
        revocation=REVOCATION,
    )

    assert decision.authorized is False
    assert "not in a verified state" in decision.reason


def test_token_is_bound_to_principal_and_binding_payload():
    record = evidence()

    assert authorization_token(record, "ops-lead") != authorization_token(
        record, "finance-lead"
    )

    changed = record.model_copy(update={"approval_id": "APR-2"})

    assert authorization_token(changed, "ops-lead") != authorization_token(
        record, "ops-lead"
    )


def test_policy_version_mismatch_between_policy_and_evidence_is_refused():
    newer = ApprovalPolicy(policy_version="policy-2027-01")

    decision = decide(evidence(), policy=newer)

    assert decision.authorized is False
    assert "Stale policy" in decision.reason


def test_trusted_principal_without_a_grant_is_refused():
    auditor = LocalTestAuthenticator(trusted_subjects=("ops-lead", "auditor"))
    record = approval_for(
        RUN, PLAN_DIGEST, SPEC_DIGEST, authenticator=auditor, approver="auditor"
    )

    decision = decide(record, auth=auditor)

    assert decision.authorized is False
    assert "may not approve" in decision.reason


def test_closed_revocation_store_fails_closed():
    store = RevocationStore()
    store.close()

    decision = decide(evidence(), rev=store)

    assert decision.authorized is False
    assert "failing closed" in decision.reason


def test_control_plane_without_identity_stack_fails_closed(monkeypatch):
    from test_control_graph import SPEC as GRAPH_SPEC
    from test_control_graph import valid_plan

    from adf.control.graph import ControlPlane
    from adf.control.ledger import EffectLedger

    monkeypatch.delenv("ADF_TEST_IDENTITY", raising=False)

    cp = ControlPlane(GRAPH_SPEC, lambda spec, attempt: valid_plan(), EffectLedger())
    decision = cp.authorize_node(
        {
            "run_id": RUN,
            "plan_digest": PLAN_DIGEST,
            "phase": Phase.VERIFIED.value,
            "approval": evidence().model_dump(mode="json"),
            "transitions": [],
        }
    )

    assert decision["authorized"] is False
    assert "not configured" in decision["authorization"]["reason"]


def test_missing_plan_digest_is_refused():
    decision = authorize(
        phase=Phase.VERIFIED.value,
        run_id=RUN,
        plan_digest=None,
        specification_digest=SPEC_DIGEST,
        evidence=evidence().model_dump(mode="json"),
        authenticator=AUTH,
        policy=POLICY,
        revocation=REVOCATION,
    )

    assert decision.authorized is False
    assert "No verified plan" in decision.reason


def test_malformed_evidence_is_refused():
    decision = authorize(
        phase=Phase.VERIFIED.value,
        run_id=RUN,
        plan_digest=PLAN_DIGEST,
        specification_digest=SPEC_DIGEST,
        evidence={"approval_id": "APR-1"},
        authenticator=AUTH,
        policy=POLICY,
        revocation=REVOCATION,
    )

    assert decision.authorized is False
    assert "malformed" in decision.reason
