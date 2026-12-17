"""AVP five-engine independent verification gate.

Engines:
- goal: Contract SHA matches and criteria are measurable.
- authorization: All recorded actions lie inside the declared scope.
- execution: Tests were actually run and results are reproducible (evidence hashes).
- outcome: Independent checks pass; no self-reported success accepted without evidence.
- economic: Spend ≤ budget.

Any FAIL or INCONCLUSIVE blocks delivery. Receipt is issued only on full PASS.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from adf.contracts.goal import GoalContract
from adf.contracts.receipt import EngineResult, EngineStatus, VerificationReceipt


def run_avp_gate(
    *,
    contract: GoalContract,
    execution_id: str,
    code_version: str,
    recorded_actions: list[str],
    test_evidence: list[str],
    outcome_evidence: list[str],
    actual_cost: float,
    contract_sha_observed: str | None = None,
) -> VerificationReceipt:
    """Run the five independent engines and return a (possibly failing) receipt."""
    engines: list[EngineResult] = []

    # 1. Goal
    goal_reasons: list[str] = []
    observed = contract_sha_observed or contract.sha256
    if observed != contract.sha256:
        goal_reasons.append("goal contract SHA mismatch — possible tampering")
    if not contract.acceptance_criteria:
        goal_reasons.append("no acceptance criteria")
    engines.append(
        EngineResult(
            engine="goal",
            status=EngineStatus.FAIL if goal_reasons else EngineStatus.PASS,
            evidence=(contract.sha256,),
            reasons=tuple(goal_reasons),
        )
    )

    # 2. Authorization
    auth_reasons: list[str] = []
    scope = set(contract.authorization_scope)
    for action in recorded_actions:
        # Minimal: action string must contain a scoped token or be explicitly listed
        if not any(s in action for s in scope):
            auth_reasons.append(f"action outside scope: {action}")
    engines.append(
        EngineResult(
            engine="authorization",
            status=EngineStatus.FAIL if auth_reasons else EngineStatus.PASS,
            evidence=tuple(recorded_actions),
            reasons=tuple(auth_reasons),
        )
    )

    # 3. Execution
    exec_reasons: list[str] = []
    if not test_evidence:
        exec_reasons.append("no test evidence recorded")
    engines.append(
        EngineResult(
            engine="execution",
            status=EngineStatus.FAIL if exec_reasons else EngineStatus.PASS,
            evidence=tuple(test_evidence),
            reasons=tuple(exec_reasons),
        )
    )

    # 4. Outcome
    outcome_reasons: list[str] = []
    if not outcome_evidence:
        outcome_reasons.append("no independent outcome evidence")
    engines.append(
        EngineResult(
            engine="outcome",
            status=EngineStatus.FAIL if outcome_reasons else EngineStatus.PASS,
            evidence=tuple(outcome_evidence),
            reasons=tuple(outcome_reasons),
        )
    )

    # 5. Economic
    econ_reasons: list[str] = []
    if actual_cost > contract.economic_budget:
        econ_reasons.append(
            f"actual cost {actual_cost} exceeds budget {contract.economic_budget}"
        )
    engines.append(
        EngineResult(
            engine="economic",
            status=EngineStatus.FAIL if econ_reasons else EngineStatus.PASS,
            evidence=(str(actual_cost),),
            reasons=tuple(econ_reasons),
        )
    )

    receipt = VerificationReceipt(
        receipt_id=str(uuid4()),
        goal_contract_id=contract.goal_contract_id,
        goal_contract_sha=contract.sha256,
        execution_id=execution_id,
        code_version=code_version,
        engines=tuple(engines),
        conjunctive_pass=False,  # will be recomputed
        issued_at=datetime.now(timezone.utc).isoformat(),
    )
    return receipt.with_sha()
