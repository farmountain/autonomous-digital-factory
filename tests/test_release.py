"""Release gate, artifact identity, canary and rollback (Week 5 Day 5)."""

import pytest

from adf.deployment.artifact import Artifact, ReleaseCandidate
from adf.deployment.canary import CanaryPolicy, StageResult, evaluate
from adf.deployment.release import (
    Component,
    GateEvidence,
    ReleaseAuthorization,
    ReleaseGate,
)
from adf.deployment.rollback import Migration, RollbackNotReady, RollbackPlan

CANDIDATE = ReleaseCandidate("digest-1", "staging", "api", "policy-2026-11")


def evidence(**overrides):
    items = {
        Component.QUALITY: GateEvidence(Component.QUALITY, True, "evidence/q.json"),
        Component.SECURITY: GateEvidence(Component.SECURITY, True, "evidence/s.json"),
        Component.TESTS: GateEvidence(Component.TESTS, True, "evidence/t.json"),
        Component.EVIDENCE: GateEvidence(Component.EVIDENCE, True, "evidence/e.json"),
        Component.ROLLBACK: GateEvidence(Component.ROLLBACK, True, "evidence/r.json"),
    }
    items.update(overrides)
    return tuple(items.values())


def authorization(**overrides):
    base = dict(
        subject="release-service",
        artifact_digest="digest-1",
        environment="staging",
        scope="api",
        policy_version="policy-2026-11",
        identity_kind="SERVICE",
    )
    base.update(overrides)
    return ReleaseAuthorization(**base)


def test_all_gates_and_bound_authorization_allow_release():
    decision = ReleaseGate().evaluate(CANDIDATE, evidence(), authorization())

    assert decision.allowed is True
    assert decision.reasons == ()


def test_missing_gate_blocks_release():
    partial = tuple(
        item for item in evidence() if item.component is not Component.TESTS
    )

    decision = ReleaseGate().evaluate(CANDIDATE, partial, authorization())

    assert decision.allowed is False
    assert "missing gate: T" in decision.reasons


def test_failed_gate_blocks_release():
    decision = ReleaseGate().evaluate(
        CANDIDATE,
        evidence(**{Component.SECURITY: GateEvidence(Component.SECURITY, False, "x")}),
        authorization(),
    )

    assert decision.allowed is False
    assert "failed gate: S" in decision.reasons


def test_passing_gate_without_evidence_is_rejected_at_construction():
    with pytest.raises(ValueError, match="passing gate needs evidence"):
        GateEvidence(Component.QUALITY, True, "")


def test_authorization_must_bind_the_exact_artifact():
    decision = ReleaseGate().evaluate(
        CANDIDATE, evidence(), authorization(artifact_digest="other")
    )

    assert decision.allowed is False
    assert "does not bind" in decision.reasons[0]


def test_authorization_must_bind_environment_and_scope():
    assert (
        ReleaseGate()
        .evaluate(CANDIDATE, evidence(), authorization(environment="production"))
        .allowed
        is False
    )
    assert (
        ReleaseGate()
        .evaluate(CANDIDATE, evidence(), authorization(scope="web"))
        .allowed
        is False
    )


def test_release_identity_must_be_a_service_identity():
    decision = ReleaseGate().evaluate(
        CANDIDATE, evidence(), authorization(identity_kind="AGENT")
    )

    assert decision.allowed is False
    assert any("service identity" in reason for reason in decision.reasons)


def test_missing_authorization_denies():
    decision = ReleaseGate().evaluate(CANDIDATE, evidence(), None)

    assert "no release authorization" in decision.reasons


def test_unknown_environment_is_rejected():
    with pytest.raises(ValueError):
        ReleaseCandidate("d", "qa", "api", "p")


def test_artifact_digest_changes_when_a_file_changes(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    first = Artifact.from_directory(tmp_path)
    (tmp_path / "a.py").write_text("x = 2\n")
    second = Artifact.from_directory(tmp_path)

    assert first.digest != second.digest
    assert first.verify(tmp_path) == ["modified: a.py"]


def test_artifact_verify_reports_missing_files(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    artifact = Artifact.from_directory(tmp_path)
    (tmp_path / "a.py").unlink()

    assert artifact.verify(tmp_path) == ["missing: a.py"]


def test_empty_artifact_directory_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="no artefacts"):
        Artifact.from_directory(tmp_path)


def test_canary_halts_on_error_rate_breach():
    policy = CanaryPolicy(stages=(10, 100), max_error_rate=0.01, min_samples=100)

    result = evaluate(policy, (StageResult(10, 200, 5),))

    assert result["verdict"] == "HALT"
    assert result["stage"] == 10


def test_canary_insufficient_below_min_samples():
    policy = CanaryPolicy(min_samples=100)

    assert evaluate(policy, (StageResult(10, 50, 0),))["verdict"] == "INSUFFICIENT"


def test_canary_without_stages_is_insufficient():
    assert evaluate(CanaryPolicy(), ())["verdict"] == "INSUFFICIENT"


def test_canary_rollout_when_all_stages_pass_and_last_is_100():
    policy = CanaryPolicy(stages=(10, 100), max_error_rate=0.01, min_samples=100)

    result = evaluate(policy, (StageResult(10, 200, 1), StageResult(100, 500, 2)))

    assert result["verdict"] == "ROLLOUT"


def test_canary_continue_when_the_last_measured_stage_is_not_100():
    policy = CanaryPolicy(stages=(10, 50, 100), max_error_rate=0.05, min_samples=100)

    result = evaluate(policy, (StageResult(10, 200, 1),))

    assert result["verdict"] == "CONTINUE"


def test_canary_policy_validation():
    with pytest.raises(ValueError):
        CanaryPolicy(stages=(50, 10))
    with pytest.raises(ValueError):
        CanaryPolicy(stages=(10, 50))
    with pytest.raises(ValueError):
        CanaryPolicy(max_error_rate=0)
    with pytest.raises(ValueError):
        CanaryPolicy(min_samples=0)


def test_stage_result_validation():
    with pytest.raises(ValueError):
        StageResult(0, 10, 0)
    with pytest.raises(ValueError):
        StageResult(10, 5, 6)


def test_rollback_ready_with_non_destructive_migration():
    plan = RollbackPlan("v2", "v1", migrations=(Migration("001"),))

    assert plan.readiness()["ready"] is True
    plan.assert_ready()


def test_rollback_refuses_destructive_migration():
    plan = RollbackPlan("v2", "v1", migrations=(Migration("002", destructive=True),))

    assert plan.schema_compatible() is False
    with pytest.raises(RollbackNotReady, match="destructive"):
        plan.assert_ready()


def test_rollback_with_in_flight_workflows_must_acknowledge_effects():
    plan = RollbackPlan("v2", "v1", in_flight_workflows=3)

    with pytest.raises(RollbackNotReady, match="in-flight"):
        plan.assert_ready()


def test_rollback_ready_with_declared_irreversible_effects():
    plan = RollbackPlan(
        "v2", "v1", in_flight_workflows=3, irreversible_effects=("payment:123",)
    )

    report = plan.readiness()

    assert report["ready"] is True
    assert report["irreversible_effects"] == ["payment:123"]
    assert report["claims_effects_undone"] is False


def test_release_candidate_requires_a_scope():
    with pytest.raises(ValueError, match="scope"):
        ReleaseCandidate("d", "staging", "", "p")


def test_migration_requires_a_version():
    with pytest.raises(ValueError, match="version"):
        Migration("")


def test_failed_gate_without_evidence_reference_is_reported():
    decision = ReleaseGate().evaluate(
        CANDIDATE,
        evidence(**{Component.QUALITY: GateEvidence(Component.QUALITY, False, "")}),
        authorization(),
    )

    assert "failed gate: Q" in decision.reasons


def test_release_decision_is_auditable():
    decision = ReleaseGate().evaluate(CANDIDATE, evidence(), authorization())

    event = decision.as_event()

    assert event["event"] == "release.decision"
    assert event["allowed"] is True
    assert event["artifact_digest"] == "digest-1"


def test_artifact_ignores_files_outside_the_include_list(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    (tmp_path / "notes.txt").write_text("ignored\n")

    artifact = Artifact.from_directory(tmp_path)

    assert list(artifact.files) == ["a.py"]


def test_artifact_verify_is_clean_when_nothing_changed(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    artifact = Artifact.from_directory(tmp_path)

    assert artifact.verify(tmp_path) == []
