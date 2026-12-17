"""Adversarial tests for the UGQM and AVP verification boundary."""

import hashlib
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from adf.avp import run_avp_gate
from adf.contracts.goal import GoalContract, QualificationStatus
from adf.contracts.receipt import (
    EngineResult,
    EngineStatus,
    EvidenceReference,
    VerificationReceipt,
)
from adf.ugqm import qualify_goal


def _contract(budget: float = 1.0):
    result = qualify_goal(
        intent="Update customer A address",
        acceptance_criteria=[
            {
                "id": "AC-1",
                "description": "Only customer A address changes",
                "measurement": "independent state diff",
            }
        ],
        authorization_scope=["crm.customer.update:customer-A:address"],
        economic_budget=budget,
        boundaries=["no other customer or field may change"],
    )
    assert result.qualified and result.contract is not None
    return result.contract


def _evidence(kind: str, evidence_id: str, payload: bytes):
    return EvidenceReference(
        evidence_id=evidence_id,
        sha256=hashlib.sha256(payload).hexdigest(),
        kind=kind,
    )


def _run(contract=None, *, actions=None, cost=0.5, resolver=True):
    contract = contract or _contract()
    test_payload = b"pytest: all checks passed"
    outcome_payload = b"independent database state diff: expected state"
    test_ref = _evidence("test", "test-run-001", test_payload)
    outcome_ref = _evidence("outcome", "db-snapshot-001", outcome_payload)
    payloads = {
        test_ref.evidence_id: test_payload,
        outcome_ref.evidence_id: outcome_payload,
    }
    def evidence_resolver(ref):
        return payloads.get(ref.evidence_id)
    return run_avp_gate(
        contract=contract,
        execution_id="execution-001",
        code_version="synthetic-v1",
        recorded_actions=actions
        if actions is not None
        else ["crm.customer.update:customer-A:address"],
        test_evidence=[test_ref],
        outcome_evidence=[outcome_ref],
        actual_cost=cost,
        evidence_resolver=evidence_resolver if resolver else None,
        contract_sha_observed=contract.sha256,
    )


def test_avp_positive_with_independently_resolved_evidence():
    receipt = _run()
    assert receipt.conjunctive_pass
    assert receipt.verify_sha()


def test_qualify_rejects_non_finite_or_negative_budget():
    for budget in (float("nan"), float("inf"), float("-inf"), -0.01):
        result = qualify_goal(
            intent="test",
            acceptance_criteria=[
                {"id": "1", "description": "x", "measurement": "y"}
            ],
            authorization_scope=["read:test"],
            economic_budget=budget,
        )
        assert result.status is QualificationStatus.FAIL
        assert result.contract is None


@pytest.mark.parametrize("cost", [float("nan"), float("inf"), float("-inf"), -0.01])
def test_avp_rejects_non_finite_or_negative_actual_cost(cost):
    receipt = _run(cost=cost)
    economic = next(engine for engine in receipt.engines if engine.engine == "economic")
    assert economic.status is EngineStatus.FAIL
    assert not receipt.conjunctive_pass


def test_authorization_rejects_substring_scope_attack():
    receipt = _run(actions=["crm.customer.update:customer-A:address;customer-B"])
    authorization = next(
        engine for engine in receipt.engines if engine.engine == "authorization"
    )
    assert authorization.status is EngineStatus.FAIL
    assert not receipt.conjunctive_pass


def test_goal_contract_content_tampering_is_detected():
    original = _contract()
    tampered = replace(original, intent="Update customer B address")
    receipt = _run(contract=tampered)
    goal = next(engine for engine in receipt.engines if engine.engine == "goal")
    assert goal.status is EngineStatus.FAIL
    assert not receipt.conjunctive_pass


def test_missing_independent_evidence_resolver_is_unknown():
    receipt = _run(resolver=False)
    execution = next(
        engine for engine in receipt.engines if engine.engine == "execution"
    )
    outcome = next(
        engine for engine in receipt.engines if engine.engine == "outcome"
    )
    assert execution.status is EngineStatus.UNKNOWN
    assert outcome.status is EngineStatus.UNKNOWN
    assert not receipt.conjunctive_pass


def test_untyped_evidence_is_not_accepted():
    contract = _contract()
    def resolver(_reference):
        return b"untrusted executor text"

    receipt = run_avp_gate(
        contract=contract,
        execution_id="execution-001",
        code_version="synthetic-v1",
        recorded_actions=["crm.customer.update:customer-A:address"],
        test_evidence=["pytest passed"],
        outcome_evidence=["database updated"],
        actual_cost=0.0,
        evidence_resolver=resolver,
        contract_sha_observed=contract.sha256,
    )
    assert not receipt.conjunctive_pass
    assert all(
        engine.status is not EngineStatus.PASS
        for engine in receipt.engines
        if engine.engine in {"execution", "outcome"}
    )



def test_evidence_digest_mismatch_is_fail_not_unknown():
    contract = _contract()
    payload = b"independent output"
    reference = EvidenceReference(
        evidence_id="tampered-output",
        sha256="0" * 64,
        kind="outcome",
    )

    def resolver(_reference):
        return payload

    receipt = run_avp_gate(
        contract=contract,
        execution_id="execution-002",
        code_version="synthetic-v1",
        recorded_actions=["crm.customer.update:customer-A:address"],
        test_evidence=[],
        outcome_evidence=[reference],
        actual_cost=0.0,
        evidence_resolver=resolver,
        contract_sha_observed=contract.sha256,
    )
    outcome = next(engine for engine in receipt.engines if engine.engine == "outcome")
    assert outcome.status is EngineStatus.FAIL
    assert not receipt.conjunctive_pass

def test_receipt_tampering_is_detected():
    receipt = _run()
    tampered = replace(receipt, sha256="0" * 64)
    assert not tampered.verify_sha()



def test_goal_contract_version_is_bound_into_digest():
    original = _contract()
    tampered = replace(original, version="ugc-v999")
    assert not tampered.verify_sha()


def test_receipt_rejects_duplicate_engine_entries():
    engines = (
        EngineResult("goal", EngineStatus.PASS, ()),
        EngineResult("authorization", EngineStatus.PASS, ()),
        EngineResult("execution", EngineStatus.PASS, ()),
        EngineResult("outcome", EngineStatus.PASS, ()),
        EngineResult("economic", EngineStatus.PASS, ()),
        EngineResult("goal", EngineStatus.PASS, ()),
    )
    with pytest.raises(ValueError):
        VerificationReceipt(
            receipt_id="receipt-duplicate",
            goal_contract_id="goal-001",
            goal_contract_sha="0" * 64,
            execution_id="execution-001",
            code_version="synthetic-v1",
            engines=engines,
            conjunctive_pass=True,
            issued_at=datetime.now(UTC).isoformat(),
        )

def test_goal_contract_rejects_invalid_budget_at_construction():
    with pytest.raises(ValueError):
        GoalContract(
            goal_contract_id="g1",
            version="v1",
            intent="test",
            boundaries=(),
            acceptance_criteria=(),
            authorization_scope=("read:test",),
            economic_budget=float("nan"),
            frozen_at="now",
            sha256="0" * 64,
        )
