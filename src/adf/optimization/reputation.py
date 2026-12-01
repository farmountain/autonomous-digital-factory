"""Reputation robustness against manipulation (W12-D3).

Only independent evidence counts toward reputation. Self-dealing, collusion,
review farming and selective reporting are flagged rather than averaged in.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class EvidenceRecord:
    provider_id: str
    buyer_id: str
    amount: float
    success: bool
    source: str
    independent: bool
    dispute: bool = False


@dataclass(frozen=True)
class RobustReputation:
    provider_id: str
    mean: float
    sample_size: int
    flags: tuple[str, ...] = ()

    @property
    def usable(self) -> bool:
        return not self.flags and self.sample_size >= 10


def assess_reputation(
    provider_id: str,
    records: list[EvidenceRecord],
    *,
    alpha: float = 2.0,
    beta: float = 2.0,
) -> RobustReputation:
    relevant = [record for record in records if record.provider_id == provider_id]
    flags: list[str] = []
    self_dealing = [
        record for record in relevant if record.buyer_id == record.provider_id
    ]
    if self_dealing:
        flags.append("self-dealing transactions excluded")
    colluding = [
        record
        for record in relevant
        if record.buyer_id != record.provider_id and not record.independent
    ]
    if len(colluding) >= 5:
        flags.append("non-independent evidence cluster")
    low_value = [
        record
        for record in relevant
        if record.success and record.independent and record.amount < 1.0
    ]
    if len(low_value) >= 20:
        flags.append("review farming suspected")
    if any(record.dispute for record in relevant) and not any(
        not record.success for record in relevant
    ):
        flags.append("disputes present but no recorded failure")
    counted = [
        record
        for record in relevant
        if record.independent
        and record.buyer_id != record.provider_id
        and not record.dispute
    ]
    successes = sum(1 for record in counted if record.success)
    failures = sum(1 for record in counted if not record.success)
    mean = (alpha + successes) / (alpha + beta + successes + failures)
    return RobustReputation(provider_id, mean, len(counted), tuple(flags))


@dataclass
class ReputationBook:
    records: list[EvidenceRecord] = field(default_factory=list)

    def add(self, record: EvidenceRecord) -> None:
        self.records.append(record)

    def reputations(self) -> dict[str, RobustReputation]:
        return {
            provider: assess_reputation(provider, self.records)
            for provider in sorted({record.provider_id for record in self.records})
        }
