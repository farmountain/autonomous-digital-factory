"""Type-specific verification and release provenance (W8-D6).

Verification is independent: the identity that generated an asset cannot be its
only verifier. A release manifest is built only from verified assets and binds
each asset digest and verification digest.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field

from adf.assets.models import AssetRecord, AssetType

Verifier = Callable[[AssetRecord], tuple[bool, tuple[str, ...]]]


def asset_digest(record: AssetRecord) -> str:
    material = json.dumps(
        {
            "key": record.identity.key,
            "lifecycle": record.lifecycle.value,
            "metadata": record.metadata,
            "relationships": [
                [item.source_key, item.relation.value, item.target_key]
                for item in record.relationships
            ],
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class VerificationResult:
    asset_key: str
    verifier_id: str
    passed: bool
    findings: tuple[str, ...] = ()
    evidence_digest: str = ""

    def as_dict(self) -> dict:
        return {
            "asset_key": self.asset_key,
            "verifier_id": self.verifier_id,
            "passed": self.passed,
            "findings": list(self.findings),
            "evidence_digest": self.evidence_digest,
        }


@dataclass
class VerificationMatrix:
    _verifiers: dict[AssetType, dict[str, Verifier]] = field(default_factory=dict)

    def register(
        self, asset_type: AssetType, verifier_id: str, verifier: Verifier
    ) -> None:
        if not verifier_id:
            raise ValueError("verifier requires an id")
        self._verifiers.setdefault(asset_type, {})
        if verifier_id in self._verifiers[asset_type]:
            raise ValueError(f"verifier {verifier_id} already registered")
        self._verifiers[asset_type][verifier_id] = verifier

    def verify(self, record: AssetRecord, *, verifier_id: str) -> VerificationResult:
        registry = self._verifiers.get(record.identity.asset_type)
        if not registry:
            raise ValueError(f"no verifier for {record.identity.asset_type}")
        if verifier_id not in registry:
            raise ValueError(f"unknown verifier {verifier_id}")
        generator = record.metadata.get("created_by")
        if generator and generator == verifier_id:
            return VerificationResult(
                asset_key=record.identity.key,
                verifier_id=verifier_id,
                passed=False,
                findings=("generator cannot be the sole verifier",),
                evidence_digest=asset_digest(record),
            )
        passed, findings = registry[verifier_id](record)
        return VerificationResult(
            asset_key=record.identity.key,
            verifier_id=verifier_id,
            passed=passed,
            findings=findings,
            evidence_digest=asset_digest(record),
        )


@dataclass(frozen=True)
class ManifestEntry:
    asset_key: str
    asset_digest: str
    verifier_id: str
    verification_digest: str


@dataclass(frozen=True)
class ReleaseManifest:
    entries: tuple[ManifestEntry, ...]
    digest: str

    def as_dict(self) -> dict:
        return {
            "digest": self.digest,
            "entries": [
                {
                    "asset_key": entry.asset_key,
                    "asset_digest": entry.asset_digest,
                    "verifier_id": entry.verifier_id,
                    "verification_digest": entry.verification_digest,
                }
                for entry in self.entries
            ],
        }


def build_manifest(
    records: list[AssetRecord], results: list[VerificationResult]
) -> ReleaseManifest:
    by_key = {result.asset_key: result for result in results}
    entries: list[ManifestEntry] = []
    for record in records:
        result = by_key.get(record.identity.key)
        if result is None or not result.passed:
            raise ValueError(f"asset {record.identity.key} is not verified")
        entries.append(
            ManifestEntry(
                asset_key=record.identity.key,
                asset_digest=asset_digest(record),
                verifier_id=result.verifier_id,
                verification_digest=result.evidence_digest,
            )
        )
    material = json.dumps(
        [entry.__dict__ for entry in sorted(entries, key=lambda e: e.asset_key)],
        sort_keys=True,
        separators=(",", ":"),
    )
    return ReleaseManifest(
        entries=tuple(sorted(entries, key=lambda e: e.asset_key)),
        digest=hashlib.sha256(material.encode("utf-8")).hexdigest(),
    )
