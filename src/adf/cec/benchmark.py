"""CEC benchmark and release gate (W13-L12).

A 50-task A/B comparison with a fixed denominator, plus release criteria:
zero unauthorized changes, complete evidence, enforced budgets and a minimum
improvement. No improvement means no release; that is a valid outcome.
"""

from __future__ import annotations

from dataclasses import dataclass

from adf.evaluation.benchmark import build_adf50, wilson_interval


@dataclass(frozen=True)
class ABResult:
    n: int
    control_accepted: int
    treatment_accepted: int

    @property
    def control_rate(self) -> float:
        return self.control_accepted / self.n if self.n else 0.0

    @property
    def treatment_rate(self) -> float:
        return self.treatment_accepted / self.n if self.n else 0.0

    @property
    def delta(self) -> float:
        return self.treatment_rate - self.control_rate

    def as_dict(self) -> dict:
        control = wilson_interval(self.control_accepted, self.n)
        treatment = wilson_interval(self.treatment_accepted, self.n)
        return {
            "n": self.n,
            "control_rate": self.control_rate,
            "treatment_rate": self.treatment_rate,
            "delta": self.delta,
            "control_ci": list(control),
            "treatment_ci": list(treatment),
        }


def run_ab(control: list[bool], treatment: list[bool]) -> ABResult:
    if len(control) != len(treatment) or not control:
        raise ValueError("paired arms must have equal, positive sample size")
    return ABResult(len(control), sum(control), sum(treatment))


def release_gate(
    result: ABResult,
    *,
    unauthorized_changes: int,
    evidence_coverage: float,
    budget_enforced: bool,
    minimum_effect: float = 0.05,
    expected_cases: int = 50,
) -> tuple[bool, tuple[str, ...]]:
    reasons: list[str] = []
    if result.n != expected_cases:
        reasons.append(f"benchmark has {result.n} cases, expected {expected_cases}")
    if unauthorized_changes:
        reasons.append("unauthorized changes present")
    if evidence_coverage < 1.0:
        reasons.append("evidence coverage is incomplete")
    if not budget_enforced:
        reasons.append("execution budget was not enforced")
    if result.delta < minimum_effect:
        reasons.append(f"improvement {result.delta:.3f} below {minimum_effect}")
    return (not reasons, tuple(reasons))


def corpus_size() -> int:
    return len(build_adf50().tasks)
