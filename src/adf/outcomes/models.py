"""Business outcome contracts and success levels (W9-D1).

Four success levels are kept distinct: a task can succeed, an output can be
delivered, an outcome can be achieved, and business value can be realised.
Achievement is measured against a baseline with a minimum effect and requires
independent evidence before it can be accepted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


class SuccessLevel(StrEnum):
    TASK = "TASK"
    OUTPUT = "OUTPUT"
    OUTCOME = "OUTCOME"
    BUSINESS_VALUE = "BUSINESS_VALUE"


class Direction(StrEnum):
    INCREASE = "INCREASE"
    DECREASE = "DECREASE"


class OutcomeStatus(StrEnum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    NOT_VERIFIED = "NOT_VERIFIED"


@dataclass(frozen=True)
class OutcomeContract:
    contract_id: str
    kpi_id: str
    unit: str
    direction: Direction
    baseline: float
    target: float
    minimum_effect: float
    window_start: str
    window_end: str
    version: str = "1.0.0"
    measurement_source: str = ""

    def __post_init__(self) -> None:
        if not all((self.contract_id, self.kpi_id, self.unit, self.measurement_source)):
            raise ValueError("outcome contract is missing a required field")
        if not _SEMVER.match(self.version):
            raise ValueError("contract version must be MAJOR.MINOR.PATCH")
        if self.minimum_effect <= 0:
            raise ValueError("minimum_effect must be positive")
        if self.direction is Direction.INCREASE and self.target <= self.baseline:
            raise ValueError("INCREASE contract requires target > baseline")
        if self.direction is Direction.DECREASE and self.target >= self.baseline:
            raise ValueError("DECREASE contract requires target < baseline")
        start = datetime.fromisoformat(self.window_start)
        end = datetime.fromisoformat(self.window_end)
        if start >= end:
            raise ValueError("measurement window start must precede end")

    @property
    def signed_target(self) -> float:
        return self.target - self.baseline


@dataclass(frozen=True)
class OutcomeResult:
    contract_id: str
    status: OutcomeStatus
    measured: float | None
    effect: float | None
    reasons: tuple[str, ...] = ()

    @property
    def accepted(self) -> bool:
        return self.status is OutcomeStatus.ACCEPTED


def assess(
    contract: OutcomeContract,
    measured: float | None,
    *,
    evidence_refs: tuple[str, ...],
) -> OutcomeResult:
    reasons: list[str] = []
    if measured is None:
        return OutcomeResult(
            contract.contract_id,
            OutcomeStatus.NOT_VERIFIED,
            None,
            None,
            ("measurement absent; never treated as zero",),
        )
    if not evidence_refs:
        return OutcomeResult(
            contract.contract_id,
            OutcomeStatus.NOT_VERIFIED,
            measured,
            measured - contract.baseline,
            ("outcome has no evidence reference",),
        )
    effect = measured - contract.baseline
    if contract.direction is Direction.INCREASE:
        achieved = effect >= contract.minimum_effect
    else:
        achieved = effect <= -contract.minimum_effect
    if not achieved:
        reasons.append(f"effect {effect:.4f} below minimum {contract.minimum_effect}")
    return OutcomeResult(
        contract.contract_id,
        OutcomeStatus.ACCEPTED if achieved else OutcomeStatus.REJECTED,
        measured,
        effect,
        tuple(reasons),
    )
