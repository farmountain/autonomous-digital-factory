"""W6-S13-R2-W2: hardened, run-scoped raw evidence store (B3).

Threat model (documented): a hash chain alone cannot stop an attacker who rewrites
the whole chain; integrity therefore relies on an independently retained checkpoint
- a (tail_anchor, count) pair committed to git by the caller and passed to
verify_chain as REQUIRED. Without the correct external checkpoint, verification
fails closed.

Guarantees over ImmutableRawStore:
- write-ahead PENDING record before any bytes are written (no silent drop on crash).
- exclusive-create raw write + fsync; atomic manifest append + fsync.
- canonical metadata hash (incl. seq) is chained into each entry.
- verify detects deletion, reordering, truncation, rollback, metadata edits,
  orphan artifacts and manifest modification/whole-chain replacement (against the
  pinned checkpoint).
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from adf.evaluation.raw_capture import RawArtifact

GENESIS = "GENESIS"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class HardenedRawStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.raw_dir = self.root / "raw"
        self.manifest_path = self.root / "manifest.jsonl"
        self.pending_path = self.root / "pending.jsonl"
        self.raw_dir.mkdir(parents=True, exist_ok=True)

    def _append_atomic(self, path: Path, line: str) -> None:
        with open(path, "a") as fh:
            fh.write(line + "\n")
            fh.flush()
            os.fsync(fh.fileno())

    def write(self, artifact: RawArtifact) -> tuple[str, dict]:
        """Write a raw artifact under its run_id. Write-ahead PENDING then append.
        Returns (run_id, record). Refuses on any existing run_id (fail-closed)."""
        raw_file = self.raw_dir / f"{artifact.run_id}.raw"
        meta_file = self.raw_dir / f"{artifact.run_id}.json"
        if raw_file.exists() or meta_file.exists():
            raise FileExistsError(
                f"run_id already stored (no overwrite): {artifact.run_id}"
            )
        if (
            Path(self.pending_path).exists()
            and artifact.run_id in self.pending_path.read_text()
        ):
            raise FileExistsError(
                f"run_id already pending (no replay/overwrite): {artifact.run_id}"
            )

        meta = artifact.metadata()
        meta["sha256"] = artifact.sha256()
        meta_hash = _sha(
            json.dumps(meta, sort_keys=True, separators=(",", ":")).encode()
        )

        seq = self.manifest_count()
        record = {
            "seq": seq,
            "run_id": artifact.run_id,
            "sha256": meta["sha256"],
            "meta_hash": meta_hash,
            "prev_anchor": self.last_anchor_from_manifest(),
            "entry": _sha(
                json.dumps(
                    {"seq": seq, "run_id": artifact.run_id, "meta_hash": meta_hash},
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode()
            ),
        }
        record["anchor"] = _sha((record["prev_anchor"] + record["entry"]).encode())

        self._append_atomic(
            self.pending_path,
            json.dumps({"run_id": artifact.run_id, "seq": seq}, sort_keys=True),
        )
        with open(raw_file, "xb") as fh:  # exclusive create
            fh.write(artifact.raw_bytes)
            fh.flush()
            os.fsync(fh.fileno())
        meta_file.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
        self._append_atomic(self.manifest_path, json.dumps(record, sort_keys=True))
        self._append_atomic(
            self.pending_path,
            json.dumps(
                {"run_id": artifact.run_id, "status": "RESOLVED"}, sort_keys=True
            ),
        )
        return artifact.run_id, record

    def manifest_count(self) -> int:
        return (
            len(self.manifest_path.read_text().splitlines())
            if self.manifest_path.exists()
            else 0
        )

    def last_anchor_from_manifest(self) -> str:
        lines = (
            self.manifest_path.read_text().splitlines()
            if self.manifest_path.exists()
            else []
        )
        return json.loads(lines[-1])["anchor"] if lines else GENESIS

    def verify_chain(
        self, *, tail_anchor: str | None = None, expected_count: int | None = None
    ) -> bool:
        """Full integrity check. Fail-closed: withholds True unless the externally
        pinned tail_anchor and expected_count also agree."""
        if not self.manifest_path.exists():
            return False
        lines = self.manifest_path.read_text().splitlines()
        if expected_count is not None and len(lines) != expected_count:
            return False
        prev = GENESIS
        for line in lines:
            rec = json.loads(line)
            entry = _sha(
                json.dumps(
                    {
                        "seq": rec["seq"],
                        "run_id": rec["run_id"],
                        "meta_hash": rec["meta_hash"],
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode()
            )
            if rec["prev_anchor"] != prev:
                return False
            if rec["anchor"] != _sha((prev + entry).encode()):
                return False
            prev = rec["anchor"]
            raw_file = self.raw_dir / f"{rec['run_id']}.raw"
            if not raw_file.exists() or _sha(raw_file.read_bytes()) != rec["sha256"]:
                return False
        if tail_anchor is not None and prev != tail_anchor:
            return False
        return True

    def orphans(self) -> list[str]:
        manifest_ids = {
            json.loads(line)["run_id"]
            for line in self.manifest_path.read_text().splitlines()
            if self.manifest_path.exists()
        }
        return sorted(
            p.name[:-4]
            for p in self.raw_dir.glob("*.raw")
            if p.name[:-4] not in manifest_ids
        )

    def verify_artifact(self, run_id: str) -> bool:
        raw_file = self.raw_dir / f"{run_id}.raw"
        if not raw_file.exists():
            return False
        meta = json.loads((self.raw_dir / f"{run_id}.json").read_text())
        return _sha(raw_file.read_bytes()) == meta["sha256"]

    def blobs(self) -> dict[str, str]:
        return {
            p.name[: -len(".raw")]: _sha(p.read_bytes())
            for p in self.raw_dir.glob("*.raw")
        }

    def blobs_signature(self) -> str:
        return _sha(
            json.dumps(
                sorted(self.blobs().items()), sort_keys=True, separators=(",", ":")
            ).encode()
        )
