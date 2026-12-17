"""VerificationReceipt — independent AVP output."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from enum import StrEnum


class EngineStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    INCONCLUSIVE = "INCONCLUSIVE"  # retained for compatibility


@dataclass(frozen=True)
class EvidenceReference:
    """Reference to evidence resolved independently by the verifier."""

    evidence_id: str
    sha256: str
    kind: str

    def __post_init__(self) -> None:
        if not self.evidence_id or not self.kind:
            raise ValueError("evidence_id and kind are required")
        if not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("evidence sha256 must be a lowercase SHA-256 hex digest")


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
        names = [engine.engine for engine in self.engines]
        if len(names) != 5 or len(set(names)) != 5 or set(names) != expected:
            raise ValueError("receipt must contain exactly five unique AVP engines")
        object.__setattr__(
            self,
            "conjunctive_pass",
            all(engine.status is EngineStatus.PASS for engine in self.engines),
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
                        "engine": engine.engine,
                        "status": engine.status.value,
                        "evidence": list(engine.evidence),
                        "reasons": list(engine.reasons),
                    }
                    for engine in self.engines
                ],
                "issued_at": self.issued_at,
                "issued_by": self.issued_by,
            },
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def verify_sha(self) -> bool:
        """Verify the receipt against its recomputed canonical digest."""
        return bool(re.fullmatch(r"[0-9a-f]{64}", self.sha256)) and hmac.compare_digest(
            self.compute_sha(), self.sha256
        )

    def with_sha(self) -> VerificationReceipt:
        """Return a copy with sha256 filled."""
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
            sha256=self.compute_sha(),
        )
