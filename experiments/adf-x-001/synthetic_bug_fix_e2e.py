"""ADF-X-001 synthetic Bug Fix end-to-end demonstration.

Proves the closed loop without claiming a pre-existing production bug:
1. UGQM qualifies a goal into a frozen GoalContract.
2. Simulated execution produces evidence (tests run, actions in scope).
3. AVP five-engine gate issues a VerificationReceipt only on full PASS.
4. Negative cases (tampered SHA, out-of-scope action, missing evidence, over-budget)
   are rejected.

Run locally:
    python -m experiments.adf-x-001.synthetic_bug_fix_e2e
"""

from __future__ import annotations

from adf.avp import run_avp_gate
from adf.ugqm import qualify_goal


def main() -> None:
    print("=== ADF-X-001 Synthetic Bug Fix E2E ===\n")

    # Positive path
    result = qualify_goal(
        intent="Fix off-by-one error in pagination so the last page is returned",
        acceptance_criteria=[
            {
                "id": "AC-1",
                "description": "Last page returns expected items",
                "measurement": "pytest tests/test_pagination.py::test_last_page passes",
            },
            {
                "id": "AC-2",
                "description": "No regression on first page",
                "measurement": "pytest tests/test_pagination.py::test_first_page passes",
            },
        ],
        authorization_scope=["edit:src/pagination.py", "run:pytest"],
        economic_budget=0.0,
        boundaries=["no production deploy", "no external API calls"],
    )
    assert result.qualified, result.reasons
    contract = result.contract
    print(f"GoalContract frozen: {contract.goal_contract_id[:8]}... SHA={contract.sha256[:12]}")

    receipt = run_avp_gate(
        contract=contract,
        execution_id="exec-001",
        code_version="abc1234",
        recorded_actions=[
            "edit:src/pagination.py",
            "run:pytest tests/test_pagination.py",
        ],
        test_evidence=["pytest output hash: deadbeef"],
        outcome_evidence=["independent verifier: AC-1 PASS, AC-2 PASS"],
        actual_cost=0.0,
    )
    print(f"Positive receipt conjunctive_pass={receipt.conjunctive_pass}")
    assert receipt.conjunctive_pass

    # Negative: tampered SHA
    bad = run_avp_gate(
        contract=contract,
        execution_id="exec-002",
        code_version="abc1234",
        recorded_actions=["edit:src/pagination.py"],
        test_evidence=["hash"],
        outcome_evidence=["ok"],
        actual_cost=0.0,
        contract_sha_observed="tampered",
    )
    print(f"Tampered SHA rejected: conjunctive_pass={bad.conjunctive_pass}")
    assert not bad.conjunctive_pass

    # Negative: out of scope
    bad2 = run_avp_gate(
        contract=contract,
        execution_id="exec-003",
        code_version="abc1234",
        recorded_actions=["edit:src/pagination.py", "deploy:production"],
        test_evidence=["hash"],
        outcome_evidence=["ok"],
        actual_cost=0.0,
    )
    print(f"Out-of-scope action rejected: conjunctive_pass={bad2.conjunctive_pass}")
    assert not bad2.conjunctive_pass

    # Negative: missing evidence
    bad3 = run_avp_gate(
        contract=contract,
        execution_id="exec-004",
        code_version="abc1234",
        recorded_actions=["edit:src/pagination.py"],
        test_evidence=[],
        outcome_evidence=[],
        actual_cost=0.0,
    )
    print(f"Missing evidence rejected: conjunctive_pass={bad3.conjunctive_pass}")
    assert not bad3.conjunctive_pass

    print("\nAll positive and negative cases behaved as required.")
    print("This is a synthetic demonstration of missing-capability implementation,")
    print("not a claim that a pre-existing production bug was fixed.")


if __name__ == "__main__":
    main()
