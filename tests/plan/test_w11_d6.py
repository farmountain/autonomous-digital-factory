"""W11-D6 — Beta reputation, evidence disputes, settlement states."""

from __future__ import annotations

import pytest

from adf.network.settlement import (
    BetaReputation,
    DisputeEvidence,
    DisputeState,
    Settlement,
    SettlementStatus,
    resolve_dispute,
)


def test_beta_reputation_reports_sample_and_uncertainty():
    reputation = BetaReputation()
    for _ in range(90):
        reputation.record_success()
    for _ in range(10):
        reputation.record_failure()
    assert reputation.sample_size == 100
    assert reputation.mean == pytest.approx(92 / 104)
    low, high = reputation.interval()
    assert low < reputation.mean < high


def test_unresolved_disputes_do_not_count_as_success_or_failure():
    reputation = BetaReputation()
    before = (reputation.alpha, reputation.beta)
    reputation.record_unresolved()
    assert (reputation.alpha, reputation.beta) == before
    assert reputation.unresolved == 1


def test_dispute_resolution_uses_evidence_not_defaults():
    buyer = DisputeEvidence("e1", "signed receipt missing", "BUYER")
    provider = DisputeEvidence("e2", "carrier delivered", "PROVIDER")
    assert resolve_dispute((buyer,)) is DisputeState.BUYER_SUPPORTED
    assert resolve_dispute((provider,)) is DisputeState.PROVIDER_SUPPORTED
    assert resolve_dispute((buyer, provider)) is DisputeState.INCONCLUSIVE
    assert resolve_dispute(()) is DisputeState.INCONCLUSIVE


def test_settlement_separates_eligibility_authorization_submission_and_confirmation():
    settlement = Settlement(120.0)
    assert (
        settlement.evaluate(penalties=20.0, evidence_complete=True)
        is SettlementStatus.ELIGIBLE
    )
    assert settlement.amount == 100.0
    with pytest.raises(PermissionError, match="not authorized"):
        settlement.submit()
    settlement.authorize(authorization_ref="finance:1")
    settlement.submit()
    settlement.confirm(provider_ref="pay:1")
    assert settlement.status is SettlementStatus.CONFIRMED


def test_negative_incomplete_evidence_or_open_dispute_blocks_settlement():
    settlement = Settlement(120.0)
    assert settlement.evaluate(evidence_complete=False) is SettlementStatus.NOT_ELIGIBLE
    assert (
        settlement.evaluate(evidence_complete=True, dispute=DisputeState.INCONCLUSIVE)
        is SettlementStatus.NOT_ELIGIBLE
    )
    with pytest.raises(PermissionError, match="not eligible"):
        settlement.authorize(authorization_ref="finance:1")
