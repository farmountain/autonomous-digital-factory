"""W6-S13-R1 Workstream 2: immutable, run-scoped raw artifact store.

Fixes B3. Records are keyed by run_id (NOT by content digest), written with
exclusive create so an existing run_id is never silently overwritten, and tracked
in a hash-chained append-only manifest so tampering, replacement or deletion is
detected against the chain. Identical outputs from different runs are retained as
separate observations.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from adf.evaluation.raw_capture import RawArtifact


class ImmutableRawStore:
    """Append-only store of raw artifacts, run-scoped."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.raw_dir = self.root / "raw"
        self.manifest_path = self.root / "manifest.jsonl"
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        if not self.manifest_path.exists():
            self.manifest_path.write_text("")

    def _next_seq(self) -> int:
        return (
            self.manifest_path.read_text().count("\n")
            if self.manifest_path.exists()
            else 0
        )

    def write(self, artifact: RawArtifact) -> str:
        """Write a raw artifact under its run_id. Refuses on collision."""
        raw_file = self.raw_dir / f"{artifact.run_id}.raw"
        meta_file = self.raw_dir / f"{artifact.run_id}.json"
        if raw_file.exists() or meta_file.exists():
            raise FileExistsError(
                f"run_id already stored: {artifact.run_id} (no overwrite)"
            )

        digest = artifact.sha256()
        with open(raw_file, "xb") as fh:  # exclusive create
            fh.write(artifact.raw_bytes)
        meta = artifact.metadata()
        meta["sha256"] = digest
        meta_file.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")

        seq = self._next_seq()
        prev = self.last_anchor()
        record = {
            "seq": seq,
            "run_id": artifact.run_id,
            "sha256": digest,
            "prev_anchor": prev,
            "entry": hashlib.sha256(
                json.dumps(
                    {"run_id": artifact.run_id, "sha256": digest}, sort_keys=True
                ).encode()
            ).hexdigest(),
        }
        chain = prev + record["entry"]
        record["anchor"] = hashlib.sha256(chain.encode()).hexdigest()
        with open(self.manifest_path, "a") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")
        return digest

    def last_anchor(self) -> str:
        """Current tail anchor; GENESIS when empty."""
        lines = self.manifest_path.read_text().splitlines()
        if not lines:
            return "GENESIS"
        return json.loads(lines[-1])["anchor"]

    def verify_chain(self) -> bool:
        """Detect insertion, deletion or modification anywhere in the manifest."""
        lines = self.manifest_path.read_text().splitlines()
        prev = "GENESIS"
        for line in lines:
            rec = json.loads(line)
            entry = hashlib.sha256(
                json.dumps(
                    {"run_id": rec["run_id"], "sha256": rec["sha256"]}, sort_keys=True
                ).encode()
            ).hexdigest()
            if rec["prev_anchor"] != prev:
                return False
            if rec["anchor"] != hashlib.sha256((prev + entry).encode()).hexdigest():
                return False
            prev = rec["anchor"]
            # content integrity: stored raw file must match its recorded digest
            raw_file = self.raw_dir / f"{rec['run_id']}.raw"
            if not raw_file.exists():
                return False
            if hashlib.sha256(raw_file.read_bytes()).hexdigest() != rec["sha256"]:
                return False
        return True

    def verify_artifact(self, run_id: str) -> bool:
        raw_file = self.raw_dir / f"{run_id}.raw"
        if not raw_file.exists():
            return False
        meta = json.loads((self.raw_dir / f"{run_id}.json").read_text())
        return hashlib.sha256(raw_file.read_bytes()).hexdigest() == meta["sha256"]
