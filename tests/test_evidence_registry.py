"""S10 registry: immutability, classification, permitted use, honest coverage."""

import pytest

from adf.evaluation.evidence_registry import (
    EvidenceClass,
    EvidenceRecord,
    EvidenceRegistry,
    EvidenceUnsupportedClaim,
)


def record(**overrides):
    base = dict(
        record_id="R-1",
        evidence_class=EvidenceClass.LIVE_EXPERIMENTAL,
        task_id="t1",
        category="dependency_resolution_dag_planning",
        spec_id="expense_management",
        planner_raw="deepseek-flash:baseline",
        harness_version="s8",
        outcome="VALID",
        cost_usd=0.04,
        failures=(),
        interventions=0,
        source_path="evidence/s8/records.json",
        source_sha256="a" * 64,
    )
    base.update(overrides)
    return EvidenceRecord(**base)


def test_insert_is_idempotent_by_digest():
    registry = EvidenceRegistry(":memory:")
    entry = record()

    assert registry.add(entry) is True
    assert registry.add(entry) is False
    assert registry.count() == 1


def test_digest_changes_with_the_record():
    assert record().digest != record(outcome="INVALID").digest


def test_coverage_counts_per_class_and_never_counts_synthetic_as_generalization():
    registry = EvidenceRegistry(":memory:")
    registry.add(record())  # live, category A
    registry.add(
        record(record_id="R-2", task_id="t2", category="evidence_collection_provenance")
    )  # live, category B

    assert registry.coverage()["generalization_supported"] is True
    assert registry.coverage()["categories_with_live_or_historical_evidence"] == sorted(
        ["dependency_resolution_dag_planning", "evidence_collection_provenance"]
    )


def test_synthetic_rows_do_not_inflate_live_coverage():
    registry = EvidenceRegistry(":memory:")
    for index in range(6):
        registry.add(
            record(
                record_id=f"S{index}",
                evidence_class=EvidenceClass.SYNTHETIC,
                category=f"fake_cat_{index}",
            )
        )

    assert registry.count(EvidenceClass.SYNTHETIC) == 6
    assert registry.coverage()["categories_with_live_or_historical_evidence"] == []
    assert registry.coverage()["generalization_supported"] is False


def test_synthetic_evidence_cannot_support_generalization():
    with pytest.raises(EvidenceUnsupportedClaim):
        EvidenceRegistry(":memory:").assert_claim_supported(
            EvidenceClass.SYNTHETIC, "generalization"
        )


def test_synthetic_evidence_supports_only_evaluator_correctness():
    registry = EvidenceRegistry(":memory:")
    registry.assert_claim_supported(EvidenceClass.SYNTHETIC, "evaluator_correctness")

    with pytest.raises(EvidenceUnsupportedClaim):
        registry.assert_claim_supported(EvidenceClass.SYNTHETIC, "candidate_comparison")


def test_generalization_requires_two_live_categories():
    registry = EvidenceRegistry(":memory:")
    registry.add(record())

    with pytest.raises(
        EvidenceUnsupportedClaim, match="not supported by registry coverage"
    ):
        registry.assert_claim_supported(
            EvidenceClass.LIVE_EXPERIMENTAL, "generalization"
        )


def test_seeded_coverage_is_honest_one_category(tmp_path):
    registry = EvidenceRegistry(tmp_path / "r.db")
    registry.add(record())

    assert registry.coverage()["categories_with_live_or_historical_evidence"] == [
        "dependency_resolution_dag_planning"
    ]


def test_experiment_and_arm_are_persisted():
    registry = EvidenceRegistry(":memory:")
    registry.add(record(record_id="R-A", experiment_id="week6_s8", arm="candidate"))
    row = registry._connection.execute(
        "SELECT experiment_id, arm FROM evidence WHERE digest = ?",
        (record(record_id="R-A", experiment_id="week6_s8", arm="candidate").digest,),
    ).fetchone()

    assert row == ("week6_s8", "candidate")


def test_coverage_reports_distinct_arms_per_category():
    registry = EvidenceRegistry(":memory:")
    registry.add(record(arm="baseline", experiment_id="week6_s8"))
    registry.add(record(record_id="R-2", arm="candidate", experiment_id="week6_s8"))
    registry.add(
        record(record_id="R-3", task_id="t3", arm="single", experiment_id="week6_s11")
    )

    arms = registry.coverage()["per_category_distinct_arms"]

    assert "baseline" in arms["dependency_resolution_dag_planning"]
    assert "candidate" in arms["dependency_resolution_dag_planning"]
