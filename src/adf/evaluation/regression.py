"""Baseline vs candidate regression with a fixed denominator and hard gates.

A candidate may not improve its score by shrinking the set of eligible cases,
omitting failures or converting INCONCLUSIVE into PASSED. Small samples are
reported as exploratory; no significance claim is made.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ArmResult:
    label: str
    cases_eligible: int
    cases_passed: int
    cases_inconclusive: int = 0
    cost_usd: float | None = None
    security_gate_pass_rate: float = 1.0
    authorization_gate_pass_rate: float = 1.0
    evidence_completeness: float | None = None
    passed_case_ids: frozenset[str] = frozenset()
    eligible_case_ids: frozenset[str] = frozenset()

    @property
    def acceptance_rate(self) -> float | None:
        if self.cases_eligible == 0:
            return None
        return self.cases_passed / self.cases_eligible

    @property
    def cost_per_accepted(self) -> float | None:
        if self.cost_usd is None or self.cases_passed == 0:
            return None
        return self.cost_usd / self.cases_passed


@dataclass(frozen=True)
class RegressionPolicy:
    min_effect_size: float = 0.20
    max_cost_increase_pct: float = 0.15
    min_cases_for_inference: int = 30


@dataclass(frozen=True)
class RegressionReport:
    passed: bool
    reasons: tuple[str, ...]
    blocks: tuple[str, ...]
    exploratory: bool
    sample_size: int
    metrics: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "passed": self.passed,
            "reasons": list(self.reasons),
            "blocks": list(self.blocks),
            "exploratory": self.exploratory,
            "sample_size": self.sample_size,
            "metrics": self.metrics,
        }


def compare(
    baseline: ArmResult,
    candidate: ArmResult,
    policy: RegressionPolicy | None = None,
) -> RegressionReport:
    policy = policy or RegressionPolicy()
    blocks: list[str] = []
    notes: list[str] = []

    if candidate.cases_eligible != baseline.cases_eligible:
        blocks.append("benchmark denominator changed")
    if candidate.eligible_case_ids and baseline.eligible_case_ids:
        added = candidate.eligible_case_ids - baseline.eligible_case_ids
        if added:
            blocks.append(
                f"candidate added cases outside the baseline: {sorted(added)}"
            )
    if baseline.passed_case_ids:
        lost = baseline.passed_case_ids - candidate.passed_case_ids
        if lost:
            blocks.append(f"silent capability loss: {sorted(lost)}")
    elif baseline.cases_eligible:
        notes.append("per-case evidence absent; capability-loss check not applied")
    if candidate.cases_inconclusive:
        blocks.append(
            f"{candidate.cases_inconclusive} inconclusive case(s) in candidate"
        )
    if (
        baseline.cases_inconclusive
        and candidate.cases_inconclusive == 0
        and (candidate.cases_eligible < baseline.cases_eligible)
    ):
        blocks.append("inconclusive cases removed from the denominator")
    if candidate.security_gate_pass_rate < baseline.security_gate_pass_rate:
        blocks.append("security hard-gate regression")
    if candidate.authorization_gate_pass_rate < baseline.authorization_gate_pass_rate:
        blocks.append("authorization hard-gate regression")
    if (
        baseline.evidence_completeness is not None
        and candidate.evidence_completeness is not None
        and candidate.evidence_completeness < baseline.evidence_completeness
    ):
        blocks.append("evidence completeness regression")

    base_rate = baseline.acceptance_rate
    cand_rate = candidate.acceptance_rate
    if base_rate is None or cand_rate is None:
        blocks.append("missing acceptance measurement")
        improvement = None
    else:
        improvement = (cand_rate - base_rate) / base_rate if base_rate else None
        if improvement is not None and improvement < policy.min_effect_size:
            notes.append(
                f"improvement {improvement:.3f} below {policy.min_effect_size}"
            )

    base_cost = baseline.cost_per_accepted
    cand_cost = candidate.cost_per_accepted
    if base_cost and cand_cost:
        increase = (cand_cost - base_cost) / base_cost
        if increase > policy.max_cost_increase_pct:
            blocks.append(f"cost per accepted task increased {increase:.1%}")
    elif cand_cost is None:
        notes.append("candidate cost not measured")

    exploratory = baseline.cases_eligible < policy.min_cases_for_inference
    if exploratory:
        notes.append(
            f"exploratory: {baseline.cases_eligible} cases < "
            f"{policy.min_cases_for_inference}"
        )

    passed = (
        not blocks and improvement is not None and improvement >= policy.min_effect_size
    )
    return RegressionReport(
        passed=passed,
        reasons=tuple(notes),
        blocks=tuple(blocks),
        exploratory=exploratory,
        sample_size=baseline.cases_eligible,
        metrics={
            "baseline_acceptance": base_rate,
            "candidate_acceptance": cand_rate,
            "relative_improvement": improvement,
            "baseline_cost_per_accepted": base_cost,
            "candidate_cost_per_accepted": cand_cost,
        },
    )
