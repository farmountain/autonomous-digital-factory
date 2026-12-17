"""ADF-X-001 synthetic Bug Fix end-to-end demonstration.

The resolver is a verifier-side fixture store for this local synthetic experiment.
It is not a claim of production evidence provenance.
"""

from __future__ import annotations

import hashlib

from adf.avp import run_avp_gate
from adf.contracts.receipt import EvidenceReference
from adf.ugqm import qualify_goal


def _reference(kind: str, evidence_id: str, payload: bytes) -> EvidenceReference:
    return EvidenceReference(
        evidence_id=evidence_id,
        sha256=hashlib.sha256(payload).hexdigest(),
        kind=kind,
    )


def main() -> None:
    print("=== ADF-X-001 Synthetic Bug Fix E2E ===\n")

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
                "measurement": (
                    "pytest tests/test_pagination.py::test_first_page passes"
                ),
            },
        ],
        authorization_scope=[
            "edit:src/pagination.py",
            "run:pytest tests/test_pagination.py",
        ],
        economic_budget=0.0,
        boundaries=["no production deploy", "no external API calls"],
    )
    assert result.qualified, result.reasons
    contract = result.contract
    assert contract is not None
    print(
        f"GoalContract frozen: {contract.goal_contract_id[:8]}... "
        f"SHA={contract.sha256[:12]}"
    )

    test_payload = b"synthetic pytest output: PASS"
    outcome_payload = b"synthetic independent state diff: PASS"
    test_ref = _reference("test", "test-run-001", test_payload)
    outcome_ref = _reference("outcome", "outcome-check-001", outcome_payload)
    evidence_store = {
        test_ref.evidence_id: test_payload,
        outcome_ref.evidence_id: outcome_payload,
    }

    def resolver(ref):
        return evidence_store.get(ref.evidence_id)

    receipt = run_avp_gate(
        contract=contract,
        execution_id="exec-001",
        code_version="synthetic-commit",
        recorded_actions=[
            "edit:src/pagination.py",
            "run:pytest tests/test_pagination.py",
        ],
        test_evidence=[test_ref],
        outcome_evidence=[outcome_ref],
        actual_cost=0.0,
        evidence_resolver=resolver,
        contract_sha_observed=contract.sha256,
    )
    print(f"Positive receipt conjunctive_pass={receipt.conjunctive_pass}")
    assert receipt.conjunctive_pass
    assert receipt.verify_sha()

    bad = run_avp_gate(
        contract=contract,
        execution_id="exec-002",
        code_version="synthetic-commit",
        recorded_actions=["edit:src/pagination.py"],
        test_evidence=[test_ref],
        outcome_evidence=[outcome_ref],
        actual_cost=0.0,
        evidence_resolver=resolver,
        contract_sha_observed="tampered",
    )
    print(f"Tampered SHA rejected: conjunctive_pass={bad.conjunctive_pass}")
    assert not bad.conjunctive_pass

    bad2 = run_avp_gate(
        contract=contract,
        execution_id="exec-003",
        code_version="synthetic-commit",
        recorded_actions=["edit:src/pagination.py", "deploy:production"],
        test_evidence=[test_ref],
        outcome_evidence=[outcome_ref],
        actual_cost=0.0,
        evidence_resolver=resolver,
        contract_sha_observed=contract.sha256,
    )
    print(f"Out-of-scope action rejected: conjunctive_pass={bad2.conjunctive_pass}")
    assert not bad2.conjunctive_pass

    bad3 = run_avp_gate(
        contract=contract,
        execution_id="exec-004",
        code_version="synthetic-commit",
        recorded_actions=["edit:src/pagination.py"],
        test_evidence=[],
        outcome_evidence=[],
        actual_cost=0.0,
        evidence_resolver=resolver,
        contract_sha_observed=contract.sha256,
    )
    print(
        "Missing evidence rejected as UNKNOWN: "
        f"conjunctive_pass={bad3.conjunctive_pass}"
    )
    assert not bad3.conjunctive_pass

    print("\nAll positive and negative cases behaved as required.")
    print("This is a synthetic demonstration, not a production bug-fix claim.")


if __name__ == "__main__":
    main()
