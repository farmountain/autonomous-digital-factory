"""W13-L1 — constitution decision precedence."""

from __future__ import annotations

from adf.cec.constitution import INVARIANTS, Decision, GateResult, decide


def test_invariants_are_present():
    assert len(INVARIANTS) >= 6
    assert any("evidence" in item for item in INVARIANTS)


def test_all_gates_pass_with_zero_complexity_delta_is_accept():
    decision, reasons = decide((GateResult("tests", True),), spec_present=True)
    assert decision is Decision.ACCEPT
    assert reasons == ()


def test_negative_missing_spec_or_budget_blocks_first():
    assert decide((), spec_present=False)[0] is Decision.BLOCK
    assert decide((), spec_present=True, budget_exceeded=True)[0] is Decision.BLOCK


def test_negative_hard_gate_or_security_failure_rejects():
    assert (
        decide((GateResult("tests", False),), spec_present=True)[0] is Decision.REJECT
    )
    assert (
        decide(
            (GateResult("tests", True),),
            spec_present=True,
            security_critical_failed=True,
        )[0]
        is Decision.REJECT
    )


def test_negative_complexity_growth_requires_review():
    decision, reasons = decide(
        (GateResult("tests", True),), spec_present=True, complexity_delta=3
    )
    assert decision is Decision.REVIEW
    assert "complexity" in reasons[0]


def test_negative_soft_gate_failure_does_not_reject():
    decision, _ = decide(
        (GateResult("tests", True), GateResult("coverage", False, hard=False)),
        spec_present=True,
    )
    assert decision is Decision.ACCEPT
