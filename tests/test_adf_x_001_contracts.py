"""Unit tests for ADF-X-EXEC-001 minimal contracts, UGQM and AVP."""

from adf.avp import run_avp_gate
from adf.contracts.goal import QualificationStatus
from adf.ugqm import qualify_goal


def test_qualify_success():
    result = qualify_goal(
        intent="Fix the bug",
        acceptance_criteria=[
            {"id": "1", "description": "tests pass", "measurement": "pytest"}
        ],
        authorization_scope=["edit:src"],
        economic_budget=0.0,
    )
    assert result.qualified
    assert result.contract is not None
    assert result.contract.sha256


def test_qualify_fail_empty_intent():
    result = qualify_goal(
        intent="",
        acceptance_criteria=[
            {"id": "1", "description": "x", "measurement": "y"}
        ],
        authorization_scope=["edit:src"],
    )
    assert result.status is QualificationStatus.FAIL
    assert not result.qualified


def test_avp_positive():
    result = qualify_goal(
        intent="Fix the bug",
        acceptance_criteria=[
            {"id": "1", "description": "tests pass", "measurement": "pytest"}
        ],
        authorization_scope=["edit:src", "run:pytest"],
        economic_budget=1.0,
    )
    contract = result.contract
    assert contract is not None
    receipt = run_avp_gate(
        contract=contract,
        execution_id="e1",
        code_version="sha",
        recorded_actions=["edit:src", "run:pytest"],
        test_evidence=["pytest ok"],
        outcome_evidence=["independent ok"],
        actual_cost=0.5,
    )
    assert receipt.conjunctive_pass
    assert receipt.sha256


def test_avp_rejects_tamper():
    result = qualify_goal(
        intent="Fix the bug",
        acceptance_criteria=[
            {"id": "1", "description": "tests pass", "measurement": "pytest"}
        ],
        authorization_scope=["edit:src"],
    )
    contract = result.contract
    assert contract is not None
    receipt = run_avp_gate(
        contract=contract,
        execution_id="e1",
        code_version="sha",
        recorded_actions=["edit:src"],
        test_evidence=["ok"],
        outcome_evidence=["ok"],
        actual_cost=0.0,
        contract_sha_observed="wrong",
    )
    assert not receipt.conjunctive_pass
    goal = next(e for e in receipt.engines if e.engine == "goal")
    assert goal.status.value == "FAIL"
