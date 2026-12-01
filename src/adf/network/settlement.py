"""Reputation, evidence-based disputes and settlement (W11-D6).

Reputation is a Beta posterior with an explicit sample size and variance.
Disputes resolve only from evidence; conflicting or missing evidence is
INCONCLUSIVE, never a default win. Settlement eligibility, authorization and
payment confirmation are separate states.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum


@dataclass
class BetaReputation:
    alpha: float = 2.0
    beta: float = 2.0
    unresolved: int = 0

    def record_success(self) -> None:
        self.alpha += 1

    def record_failure(self) -> None:
        self.beta += 1

    def record_unresolved(self) -> None:
        self.unresolved += 1

    @property
    def mean(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    @property
    def variance(self) -> float:
        total = self.alpha + self.beta
        return (self.alpha * self.beta) / (total * total * (total + 1))

    @property
    def sample_size(self) -> int:
        return int(self.alpha + self.beta - 4)

    def interval(self) -> tuple[float, float]:
        spread = 1.96 * math.sqrt(self.variance)
        return (max(0.0, self.mean - spread), min(1.0, self.mean + spread))


class DisputeState(StrEnum):
    OPENED = "OPENED"
    EVIDENCE_COLLECTION = "EVIDENCE_COLLECTION"
    BUYER_SUPPORTED = "BUYER_SUPPORTED"
    PROVIDER_SUPPORTED = "PROVIDER_SUPPORTED"
    INCONCLUSIVE = "INCONCLUSIVE"
    CLOSED = "CLOSED"


@dataclass(frozen=True)
class DisputeEvidence:
    evidence_id: str
    source: str
    supports: str  # "BUYER" | "PROVIDER"


def resolve_dispute(evidence: tuple[DisputeEvidence, ...]) -> DisputeState:
    if not evidence:
        return DisputeState.INCONCLUSIVE
    buyers = sum(1 for item in evidence if item.supports == "BUYER")
    providers = sum(1 for item in evidence if item.supports == "PROVIDER")
    if buyers and providers:
        return DisputeState.INCONCLUSIVE
    if buyers:
        return DisputeState.BUYER_SUPPORTED
    if providers:
        return DisputeState.PROVIDER_SUPPORTED
    return DisputeState.INCONCLUSIVE


class SettlementStatus(StrEnum):
    NOT_ELIGIBLE = "NOT_ELIGIBLE"
    ELIGIBLE = "ELIGIBLE"
    AUTHORIZED = "AUTHORIZED"
    SUBMITTED = "SUBMITTED"
    CONFIRMED = "CONFIRMED"


@dataclass
class Settlement:
    contract_amount: float
    status: SettlementStatus = SettlementStatus.NOT_ELIGIBLE
    amount: float = 0.0
    authorization_ref: str = ""

    def evaluate(
        self,
        *,
        penalties: float = 0.0,
        evidence_complete: bool,
        dispute: DisputeState | None = None,
    ) -> SettlementStatus:
        if penalties < 0:
            raise ValueError("penalties cannot be negative")
        if not evidence_complete:
            self.status = SettlementStatus.NOT_ELIGIBLE
            return self.status
        if dispute in {DisputeState.INCONCLUSIVE, DisputeState.OPENED}:
            self.status = SettlementStatus.NOT_ELIGIBLE
            return self.status
        self.amount = max(0.0, self.contract_amount - penalties)
        self.status = SettlementStatus.ELIGIBLE
        return self.status

    def authorize(self, *, authorization_ref: str) -> None:
        if self.status is not SettlementStatus.ELIGIBLE:
            raise PermissionError("settlement is not eligible")
        if not authorization_ref:
            raise PermissionError("authorization reference is required")
        self.authorization_ref = authorization_ref
        self.status = SettlementStatus.AUTHORIZED

    def submit(self) -> None:
        if self.status is not SettlementStatus.AUTHORIZED:
            raise PermissionError("settlement is not authorized")
        self.status = SettlementStatus.SUBMITTED

    def confirm(self, *, provider_ref: str) -> None:
        if self.status is not SettlementStatus.SUBMITTED:
            raise PermissionError("settlement is not submitted")
        if not provider_ref:
            raise ValueError("provider reference is required")
        self.status = SettlementStatus.CONFIRMED
