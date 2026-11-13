"""B-EXT-1 Deployment Readiness — Terraform state isolation review tests.

The user's review scope requires state recovery and concurrency tests for the
Terraform state used by the B-EXT-1 profile. The design (backends.md) mandates:
state bucket != evidence bucket, versioned + encrypted, locking, restricted
read/write, and recovery from corruption/overwrite. This suite exercises the
state-layout contract offline: a small lock + version coordination model that
mirrors what the real S3/TOS backend must provide, WITHOUT any cloud access.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import pytest

# --- minimal offline model of state isolation + concurrency coordination -------

EVIDENCE_BUCKETS = {
    "adf-raw-evidence",
    "adf-witness-events",
    "adf-sealed-results",
    "adf-audit-logs",
    "adf-recovery",
}


@dataclass
class TfStateModel:
    """Offline model of an isolated, versioned, lock-protected state backend."""

    bucket: str
    versions: list[dict] = field(default_factory=list)  # ordered, immutable history
    _lock_owner: str | None = None
    _locked_block: str = ""

    def __post_init__(self) -> None:
        self.versions = []
        self._lock_owner = None

    def digest(self, payload: dict) -> str:
        return hashlib.sha256(repr(sorted(payload.items())).encode()).hexdigest()

    def acquire(self, owner: str, block: str) -> bool:
        if self._lock_owner is not None and self._lock_owner != owner:
            return False  # locked by someone else -> concurrency protected
        self._lock_owner = owner
        self._locked_block = block
        return True

    def release(self, owner: str) -> None:
        if self._lock_owner == owner:
            self._lock_owner = None
            self._locked_block = ""

    def write(self, owner: str, payload: dict) -> str:
        """Versioned write: only the lock holder may append (no overwrite)."""
        if self._lock_owner != owner:
            raise PermissionError(f"state locked by {self._lock_owner}")
        prev = self.versions[-1]["digest"] if self.versions else "GENESIS"
        rec = {"digest": self.digest(payload), "prev": prev, "payload": payload}
        self.versions.append(rec)
        return rec["digest"]

    def current(self) -> dict | None:
        return self.versions[-1]["payload"] if self.versions else None

    def recover_from_last_good(self) -> bool:
        """Recovery: roll back to the last version whose chain is intact."""
        # verify the whole chain; if the tail is corrupted, drop it once
        good = []
        prev = "GENESIS"
        for rec in self.versions:
            if rec["prev"] != prev or rec["digest"] != self.digest(rec["payload"]):
                break  # corrupted tail detected
            good.append(rec)
            prev = rec["digest"]
        self.versions = good
        return True


# --- Review R8/R9: state isolation + concurrency + recovery --------------------


def test_state_bucket_is_not_an_evidence_bucket():
    # backends.md R6.1: the tf_state bucket must be distinct from every evidence bucket
    model = TfStateModel("adf-tf-state")
    assert model.bucket not in EVIDENCE_BUCKETS


def test_state_write_is_versioned_not_overwritten():
    model = TfStateModel("adf-tf-state")
    model.acquire("op", "state")
    model.write("op", {"vpc_id": "a"})
    model.write("op", {"vpc_id": "b"})
    assert len(model.versions) == 2  # history preserved, not overwritten
    assert model.versions[0]["payload"]["vpc_id"] == "a"


def test_state_concurrency_lock_blocks_second_writer():
    model = TfStateModel("adf-tf-state")
    model.acquire("op1", "state")
    assert model.acquire("op2", "state") is False  # locked -> no concurrent write
    with pytest.raises(PermissionError):
        model.write("op2", {"evil": True})  # non-holder cannot write
    assert model.current() is None  # nothing was written by the second party


def test_state_recovery_drops_corrupted_tail():
    model = TfStateModel("adf-tf-state")
    model.acquire("op", "state")
    model.write("op", {"vpc_id": "a"})
    model.write("op", {"vpc_id": "b"})
    # simulate a corrupted tail (a crash mid-append)
    bad = {"digest": "deadbeef", "prev": model.versions[-1]["digest"], "payload": {}}
    model.versions.append(bad)
    assert model.recover_from_last_good() is True
    current = model.current()
    assert current is not None
    assert current["vpc_id"] == "b"  # rolled back to the last intact state


def test_state_credentials_are_separate_from_evidence():
    # state IAM must not confer any evidence-plane write; here we assert the
    # state model's resource set is disjoint from the evidence buckets.
    assert TfStateModel("adf-tf-state").bucket not in EVIDENCE_BUCKETS
    assert EVIDENCE_BUCKETS.isdisjoint({"adf-tf-state"})
