"""VerificationReceipt — independent AVP output.

Issued only after all five engines return PASS. Conjunctive: any FAIL or
INCONCLUSIVE makes the whole receipt invalid for delivery.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4


class EngineStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True)
class EngineResult:
    engine: str
    status: EngineStatus
    evidence: tuple[str, ...]
    reasons: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.engine:
            raise ValueError("engine name is required")


@dataclass(frozen=True)
class VerificationReceipt:
    receipt_id: str
    goal_contract_id: str
    goal_contract_sha: str
    execution_id: str
    code_version: str
    engines: tuple[EngineResult, ...]
    conjunctive_pass: bool
    issued_at: str
    issued_by: str = "avp-independent"
    sha256: str = ""

    def __post_init__(self) -> None:
        if not self.receipt_id or not self.goal_contract_id:
            raise ValueError("receipt_id and goal_contract_id are required")
        expected = {"goal", "authorization", "execution", "outcome", "economic"}
        actual = {e.engine for e in self.engines}
        if actual != expected:
            raise ValueError(f"receipt must contain exactly the five engines: {expected}")
        # recompute conjunctive if not set consistently
        object.__setattr__(
            self,
            "conjunctive_pass",
            all(e.status is EngineStatus.PASS for e in self.engines),
        )

    def compute_sha(self) -> str:
        material = json.dumps(
            {
                "receipt_id": self.receipt_id,
                "goal_contract_id": self.goal_contract_id,
                "goal_contract_sha": self.goal_contract_sha,
                "execution_id": self.execution_id,
                "code_version": self.code_version,
                "engines": [
                    {
                        "engine": e.engine,
                        "status": e.status.value,
                        "evidence": list(e.evidence),
                        "reasons": list(e.reasons),
                    }
                    for e in self.engines
                ],
                "issued_at": self.issued_at,
                "issued_by": self.issued_by,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def with_sha(self) -> VerificationReceipt:
        """Return a copy with sha256 filled."""
        sha = self.compute_sha()
        return VerificationReceipt(
            receipt_id=self.receipt_id,
            goal_contract_id=self.goal_contract_id,
            goal_contract_sha=self.goal_contract_sha,
            execution_id=self.execution_id,
            code_version=self.code_version,
            engines=self.engines,
            conjunctive_pass=self.conjunctive_pass,
            issued_at=self.issued_at,
            issued_by=self.issued_by,
            sha256=sha,
        )
