"""Causal evaluation registry (W12-D4).

An experiment must be registered before evaluation, name its hypothesis and
minimum sample, and its causal claim is allowed only when parallel trends are
tested and pass. Otherwise the result is association or inconclusive.
"""

from __future__ import annotations

from dataclasses import dataclass

from adf.outcomes.attribution import AttributionResult, ClaimLevel


@dataclass(frozen=True)
class ExperimentSpec:
    experiment_id: str
    hypothesis: str
    metric: str
    minimum_sample: int
    treatment: str
    control: str
    pre_registered_at: str

    def __post_init__(self) -> None:
        if not all(
            (
                self.experiment_id,
                self.hypothesis,
                self.metric,
                self.treatment,
                self.control,
                self.pre_registered_at,
            )
        ):
            raise ValueError("experiment spec is missing a required field")
        if self.minimum_sample < 1:
            raise ValueError("minimum sample must be positive")


@dataclass(frozen=True)
class CausalVerdict:
    experiment_id: str
    status: str
    effect: float | None
    claim_level: ClaimLevel | None
    reasons: tuple[str, ...] = ()


class CausalRegistry:
    def __init__(self) -> None:
        self._specs: dict[str, ExperimentSpec] = {}

    def register(self, spec: ExperimentSpec) -> None:
        if spec.experiment_id in self._specs:
            raise ValueError(f"experiment {spec.experiment_id} already registered")
        self._specs[spec.experiment_id] = spec

    def evaluate(
        self,
        experiment_id: str,
        *,
        result: AttributionResult,
        sample_size: int,
    ) -> CausalVerdict:
        spec = self._specs.get(experiment_id)
        if spec is None:
            raise ValueError(f"unregistered experiment {experiment_id}")
        if sample_size < spec.minimum_sample:
            return CausalVerdict(
                experiment_id,
                "INCONCLUSIVE",
                result.effect,
                None,
                (f"sample {sample_size} below minimum {spec.minimum_sample}",),
            )
        if result.claim_level is ClaimLevel.CAUSAL and not result.acceptable:
            return CausalVerdict(
                experiment_id,
                "ASSOCIATION_ONLY",
                result.effect,
                ClaimLevel.ASSOCIATION,
                result.reasons,
            )
        return CausalVerdict(
            experiment_id,
            "CAUSAL" if result.claim_level is ClaimLevel.CAUSAL else "ASSOCIATION_ONLY",
            result.effect,
            result.claim_level,
            result.reasons,
        )
