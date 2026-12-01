"""W12-D3 — manipulation-resistant reputation."""

from __future__ import annotations

from adf.optimization.reputation import EvidenceRecord, assess_reputation


def record(**overrides) -> EvidenceRecord:
    base = dict(
        provider_id="p1",
        buyer_id="b1",
        amount=10.0,
        success=True,
        source="carrier",
        independent=True,
    )
    base.update(overrides)
    return EvidenceRecord(**base)


def test_independent_evidence_updates_reputation():
    records = [record() for _ in range(12)]
    result = assess_reputation("p1", records)
    assert result.sample_size == 12
    assert result.mean > 0.5
    assert result.usable is True


def test_self_dealing_is_excluded_and_flagged():
    records = [record(buyer_id="p1") for _ in range(6)]
    result = assess_reputation("p1", records)
    assert result.sample_size == 0
    assert "self-dealing" in result.flags[0]


def test_negative_collusion_review_farming_and_selective_reporting_are_flagged():
    colluding = [record(independent=False) for _ in range(5)]
    assert any("cluster" in flag for flag in assess_reputation("p1", colluding).flags)

    farming = [record(amount=0.5) for _ in range(20)]
    assert any("farming" in flag for flag in assess_reputation("p1", farming).flags)

    selective = [record(), record(dispute=True)]
    assert any("failure" in flag for flag in assess_reputation("p1", selective).flags)


def test_negative_disputes_are_not_counted_as_success():
    records = [record(), record(dispute=True)]
    result = assess_reputation("p1", records)
    assert result.sample_size == 1
    assert result.mean < 1.0
