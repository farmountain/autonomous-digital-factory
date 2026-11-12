"""S13-R3 v3.1 Phase A: gating tests (offline, deterministic). Exercises the
normative IMPLEMENTATION ACCEPTANCE CRITERIA (recovery ordering, per-attempt PENDING,
A10 hard gate, bias monitor) and the evidence lifecycle fail-closed behaviour."""

import pytest

from adf.control.evidence_lifecycle import (
    ABORTED,
    CAPTURED,
    PENDING,
    RECOVERY,
    SEALED,
    VERIFIED,
    EvidenceLog,
    allowed_transition,
)
from adf.governance.bias_monitor import INCONCLUSIVE, VALID, ValidityMonitor
from adf.governance.claims_gate import ClaimsGate
from adf.governance.witness_gate import GuardedInvocation, WitnessLog


# --- V3-03: lifecycle fail-closed + transitions -------------------------------
def test_illegal_transition_is_rejected():
    assert allowed_transition(VERIFIED, SEALED) is True
    assert allowed_transition(SEALED, ABORTED) is False  # terminal is terminal
    assert allowed_transition(PENDING, SEALED) is False  # no short-circuit


def test_single_terminal_per_unit():
    log = EvidenceLog()
    log.append("u1", 1, PENDING)
    log.append("u1", 2, CAPTURED)
    log.append("u1", 3, VERIFIED)
    log.append("u1", 4, SEALED)
    with pytest.raises(ValueError):
        log.append("u1", 5, ABORTED)  # terminal already present


def test_recovery_and_chain():
    log = EvidenceLog()
    log.append("u1", 1, PENDING)
    log.append("u1", 2, RECOVERY)
    log.append("u1", 3, ABORTED)
    assert log.verify_chain()
    assert log.state_of("u1") == ABORTED


def test_itt_denominator_counts_aborted():
    log = EvidenceLog()
    log.append("a", 1, PENDING)
    log.append("a", 2, CAPTURED)
    log.append("a", 3, VERIFIED)
    log.append("a", 4, SEALED)
    log.append("b", 1, PENDING)
    log.append("b", 2, ABORTED)
    assert "a" in log.itt_denominator() and "b" in log.itt_denominator()


# --- V3.1-2: per-attempt witnessed PENDING before every invocation -------------
def counter():
    calls = {"n": 0}

    def planner(unit, attempt, nonce):
        calls["n"] += 1
        return (unit, attempt, nonce)

    return calls, planner


def test_every_invocation_and_retry_has_a_witnessed_pending():
    calls, planner = counter()
    gate = GuardedInvocation(planner, WitnessLog())

    gate.invoke("u1")
    gate.invoke("u1")  # retry attempt 2

    assert calls["n"] == 2
    assert gate.last_attempt("u1") == 2

    w = gate._witness
    assert (
        sum(1 for e in w._entries if e["unit"] == "u1") == 2
    )  # distinct PENDING per attempt


def test_fail_closed_when_pending_not_witnessed():
    calls, planner = counter()

    class DenyWitness(WitnessLog):
        def witnessed(self, rec_id):
            return False

    gate = GuardedInvocation(planner, DenyWitness())
    with pytest.raises(RuntimeError):
        gate.invoke("u1")  # no witnessed PENDING -> refuse, no planner call
    assert calls["n"] == 0


# --- V3.1-5: online proxy-blind bias monitor ---------------------------------
def test_threshold_blocks_confirmatory():
    m = ValidityMonitor()
    for i in range(20):
        m.update(f"a{i}", "baseline", INCONCLUSIVE)  # 100% inconclusive -> over 5%
    assert m.blocks_confirmatory()
    assert any(
        r.code in ("INCONCLUSIVE_OVER", "DIFFERENTIAL_OVER") for r in m.residuals()
    )


def test_proxy_cluster_detection_blocks():
    m = ValidityMonitor()
    seq = [VALID] * 2 + [INCONCLUSIVE] * 3 + [VALID] * 2
    for i, v in enumerate(seq):
        m.update(f"u{i}", "baseline", v)
    assert any(r.code == "PROXY_CLUSTER" for r in m.residuals())
    assert m.blocks_confirmatory()


# --- V3-08 + V3.1-3: claims gate ---------------------------------------------
def test_confirmatory_claim_requires_provider_receipt():
    g = ClaimsGate()
    v = g.authorize(
        claim_type="descriptive_counts",
        axis="planner_quality",
        numerator=2,
        denominator=3,
        evidence_class="LIVE",
        provider_receipt=False,
        monitor_blocks=False,
    )
    assert v.allowed is False
    assert any("A10" in r for r in v.reasons)


def test_monitor_block_and_numerics_rejected():
    g = ClaimsGate()
    assert (
        g.authorize(
            claim_type="candidate_is_better",
            axis="planner_quality",
            numerator=2,
            denominator=3,
            evidence_class="LIVE",
            provider_receipt=True,
            monitor_blocks=False,
        ).allowed
        is False
    )
    assert (
        g.authorize(
            claim_type="descriptive_counts",
            axis="planner_quality",
            numerator=4,
            denominator=3,
            evidence_class="LIVE",
            provider_receipt=True,
            monitor_blocks=False,
        ).allowed
        is False
    )


def test_valid_confirmatory_claim_passes():
    v = ClaimsGate().authorize(
        claim_type="descriptive_counts",
        axis="planner_quality",
        numerator=2,
        denominator=3,
        evidence_class="LIVE",
        provider_receipt=True,
        monitor_blocks=False,
    )
    assert v.allowed is True
