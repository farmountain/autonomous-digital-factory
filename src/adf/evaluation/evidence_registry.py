"""S10: Evaluation Evidence Registry (durable foundation, not a runner).

Every row is immutable (keyed by canonical digest), classified into one of four
evidence classes, and bound to a provenance source (path + sha256). Permitted use
is enforced: synthetic evidence may validate the evaluator but never supports
generalization; live-experimental evidence supports repeatability within a spec,
not cross-task generalization. Coverage is reported, never optimised.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class EvidenceClass(StrEnum):
    HISTORICAL = "historical"
    CONTROLLED_BENCHMARK = "controlled_benchmark"
    SYNTHETIC = "synthetic"
    LIVE_EXPERIMENTAL = "live_experimental"


# evidence class -> claims it may support (claims are opt-in)
PERMITTED_USE = {
    EvidenceClass.HISTORICAL: {
        "baseline",
        "provenance",
        "repeatability",
        "generalization",
    },
    EvidenceClass.CONTROLLED_BENCHMARK: {"repeatability"},
    EvidenceClass.SYNTHETIC: {"evaluator_correctness"},
    EvidenceClass.LIVE_EXPERIMENTAL: {
        "candidate_comparison",
        "repeatability",
        "generalization",
    },
}


def canonical_digest(payload: dict) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class EvidenceRecord:
    record_id: str
    evidence_class: EvidenceClass
    task_id: str
    category: str
    spec_id: str
    planner_raw: str
    harness_version: str
    outcome: str  # VALID / INVALID / INCONCLUSIVE
    cost_usd: float | None
    failures: tuple[str, ...]
    interventions: int
    source_path: str
    source_sha256: str

    def to_payload(self) -> dict:
        return {
            "record_id": self.record_id,
            "evidence_class": self.evidence_class.value,
            "task_id": self.task_id,
            "category": self.category,
            "spec_id": self.spec_id,
            "planner": self.planner_raw,
            "harness_version": self.harness_version,
            "outcome": self.outcome,
            "cost_usd": self.cost_usd,
            "failures": list(self.failures),
            "interventions": self.interventions,
            "source_path": self.source_path,
            "source_sha256": self.source_sha256,
        }

    @property
    def digest(self) -> str:
        return canonical_digest(self.to_payload())


class EvidenceUnsupportedClaim(PermissionError):
    pass


class EvidenceRegistry:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS evidence (
                digest TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                evidence_class TEXT NOT NULL,
                category TEXT NOT NULL,
                outcome TEXT NOT NULL,
                source_path TEXT NOT NULL,
                inserted_at TEXT NOT NULL DEFAULT ''
            );
            """
        )
        self._connection.commit()

    def add(self, record: EvidenceRecord) -> bool:
        """Idempotent by digest. Returns True when a new record is stored."""

        cursor = self._connection.execute(
            "INSERT OR IGNORE INTO evidence "
            "(digest, payload, evidence_class, category, outcome, source_path, "
            "inserted_at) "
            "VALUES (?, ?, ?, ?, ?, ?, '')",
            (
                record.digest,
                json.dumps(record.to_payload(), sort_keys=True),
                record.evidence_class.value,
                record.category,
                record.outcome,
                record.source_path,
            ),
        )
        self._connection.commit()
        return cursor.rowcount == 1

    def count(self, evidence_class: EvidenceClass | None = None) -> int:
        if evidence_class is None:
            return int(
                self._connection.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]
            )
        row = self._connection.execute(
            "SELECT COUNT(*) FROM evidence WHERE evidence_class = ?",
            (evidence_class.value,),
        ).fetchone()
        return int(row[0])

    def coverage(self) -> dict:
        """Categories with genuine execution evidence, by class."""

        categories_with = {}
        rows = self._connection.execute(
            "SELECT DISTINCT category, evidence_class FROM evidence"
        ).fetchall()
        for category, evidence_class in rows:
            categories_with.setdefault(category, set()).add(evidence_class)

        per_class = {}
        for cls in EvidenceClass:
            per_class[cls.value] = self.count(cls)

        live_categories = [
            category
            for category, classes in categories_with.items()
            if EvidenceClass.LIVE_EXPERIMENTAL in classes
            or EvidenceClass.HISTORICAL in classes
        ]

        return {
            "records_total": self.count(),
            "per_class": per_class,
            "categories_with_live_or_historical_evidence": sorted(live_categories),
            "generalization_supported": len(live_categories) >= 2,
            "note": (
                "generalization requires >=2 distinct task categories with "
                "live/historical evidence; synthetic rows never count"
            ),
        }

    def assert_claim_supported(
        self, record: EvidenceRecord | EvidenceClass, claim: str
    ) -> None:
        cls = record if isinstance(record, EvidenceClass) else record.evidence_class
        permitted = PERMITTED_USE[cls]

        if claim == "generalization" and cls in {
            EvidenceClass.SYNTHETIC,
            EvidenceClass.CONTROLLED_BENCHMARK,
        }:
            raise EvidenceUnsupportedClaim(
                f"{cls.value} evidence cannot support {claim}"
            )

        if claim not in permitted:
            raise EvidenceUnsupportedClaim(
                f"{cls.value} evidence does not permit the claim: {claim}"
            )

        if claim == "generalization":
            if self.coverage()["generalization_supported"] is False:
                raise EvidenceUnsupportedClaim(
                    "cross-task generalization not supported by registry coverage"
                )
