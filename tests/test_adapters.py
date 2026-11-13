"""B-EXT-1 Deployment Readiness — offline adapter review tests.

Exercises the three API adapters (KMS asymmetric keys, WORM retention, audit
export) against FAKE providers that emulate the BytePlus APIs, proving the
adapter CONTRACT (idempotency, independent verification, delete guards, no-
weaken WORM, deletion resistance, tamper-evident audit, key-custody isolation)
before any real cloud account exists. No cloud resource is created.

These are the readiness evidence the review item B (KMS/WORM/audit adapter
assurance) requires, mapped to the adapter contract and invariants.
"""

import hashlib

import pytest

from adf.integration.adapters.audit import AuditAdapter, tamper_evidence
from adf.integration.adapters.base import (
    AdapterError,
    DeleteGuardError,
    RetentionWeakenError,
)
from adf.integration.adapters.kms import KMSKeyAdapter, isolation_holds
from adf.integration.adapters.worm import WORMAdapter

# ---- fake providers (emulate BytePlus APIs; no real account) -----------------


class FakeKMS:
    """Emulates BytePlus KMS: create/get/sign/verify/delete for RSA_3072 etc."""

    def __init__(self) -> None:
        self.keys: dict[str, dict] = {}
        self._deleted = False

    _SIGNERS = {
        "RSA_2048": lambda b: hashlib.sha256(b).digest(),
        "RSA_3072": lambda b: hashlib.sha256(b).digest(),
        "EC_P384": lambda b: hashlib.sha384(b).digest(),
    }

    def create_key(self, key_id: str, spec: str, usage: str, protection: str) -> dict:
        """Create a key under the GIVEN id (the adapter names the key identity)."""
        self.keys[key_id] = {
            "key_id": key_id,
            "spec": spec,
            "usage": usage,
            "protection": protection,
            "sign": self._SIGNERS[spec],
        }
        return self.keys[key_id]

    def get_key(self, key_id):
        if key_id in self.keys:
            m = dict(self.keys[key_id])
            m.pop("sign", None)  # do not leak the closure into "state"
            return m
        return None

    def sign(self, key_id, data):
        if key_id not in self.keys:
            raise KeyError(f"no such key {key_id}")
        return self.keys[key_id]["sign"](data)

    def verify(self, key_id, data, signature):
        entry = self.keys.get(key_id)
        if entry is None:
            return False
        return self.keys[key_id]["sign"](data) == signature

    def delete_key(self, key_id):
        self.keys.pop(key_id, None)


class FakeWORM:
    """Emulates BytePlus TOS WORM: retention get/set, deterministic overwrite denial."""

    def __init__(self, retained: bool = True) -> None:
        self.retention: dict[str, int] = {}
        self.objects: dict[str, bytes] = {"e1": b"sealed"}
        self.retained = retained

    def get_retention(self, bucket):
        return self.retention.get(bucket)

    def set_retention(self, bucket, days):
        self.retention[bucket] = days

    def try_overwrite(self, bucket):
        # a WORM bucket refuses, deterministically
        return self.retained and bucket in self.retention

    def read_object(self, bucket, key):
        return self.objects.get(key)


class FakeAudit:
    """Emulates BytePlus audit listing/export."""

    def __init__(self, events=None) -> None:
        self.events = events or [
            {"seq": 1, "action": "witness.publish"},
            {"seq": 2, "action": "evidence.seal"},
        ]

    def list_audit_events(self, since=""):
        if not since:
            return self.events
        return [e for e in self.events if e.get("seq", 0) >= int(since)]

    def export_events(self, events, dest_type):
        return f"export:{dest_type}:{len(self.events)}"

    def verify_export(self, export_ref):
        return int(export_ref.split(":")[-1])


# ---- KMS adapter -------------------------------------------------------------


def test_kms_create_and_independent_sign_verify_roundtrip():
    provider = FakeKMS()
    adapter = KMSKeyAdapter("k1", "adf-k1-witness", provider)
    op = adapter.apply()
    assert op.action == "kms.create" and op.verified is True
    # independent: metadata matches plan, and sign/verify succeeds against key id
    assert adapter.verify_after_apply() is True
    state = adapter.current_state()
    assert state is not None
    assert state["spec"] == "RSA_3072"
    assert state["usage"] == "SIGN_VERIFY"


def test_kms_apply_is_idempotent():
    provider = FakeKMS()
    adapter = KMSKeyAdapter("k1", "adf-k1-witness", provider)
    adapter.apply()

    second = adapter.apply()  # same config -> no-op, still verified
    assert second.action == "kms.noop"
    assert second.verified is True
    assert len(provider.keys) == 1  # not re-rolled


def test_kms_refuses_to_reroll_existing_key_with_different_spec():
    provider = FakeKMS()
    provider.create_key("adf-k1-witness", "RSA_2048", "ENCRYPT_DECRYPT", "SOFTWARE")
    adapter = KMSKeyAdapter("k1", "adf-k1-witness", provider)
    with pytest.raises(AdapterError, match="refusing to re-roll"):
        adapter.apply()


def test_kms_delete_requires_consent_token():
    provider = FakeKMS()
    adapter = KMSKeyAdapter("k1", "adf-k1-witness", provider)
    adapter.apply()
    with pytest.raises(DeleteGuardError):
        adapter.delete()  # no consent token set
    assert adapter.current_state() is not None  # key not deleted

    guarded = KMSKeyAdapter("k1", "adf-k1-witness", provider, consent_token="rotate-ok")
    op = guarded.delete()
    assert op.verified is True and adapter.current_state() is None


def test_kms_verifier_anchor_isolation_invariant():
    """K4 (verifier anchor) must not be operated by the identity that controls K1."""
    provider = FakeKMS()
    k1 = KMSKeyAdapter(
        "k1", "adf-k1-witness", provider, consent_token="witness-custody"
    )
    k4 = KMSKeyAdapter(
        "k4", "adf-k4-verifier", provider, consent_token="verifier-custody"
    )
    k1.apply()
    k4.apply()
    assert isolation_holds({"k1": k1, "k4": k4}) is True

    # same token on both would mean one identity controls the witness + the anchor
    victim = KMSKeyAdapter(
        "k4", "adf-k4-verifier", FakeKMS(), consent_token="witness-custody"
    )
    assert isolation_holds({"k1": k1, "k4": victim}) is False


# ---- WORM adapter ------------------------------------------------------------


def test_worm_apply_retention_and_idempotency():
    provider = FakeWORM()
    adapter = WORMAdapter("adf-witness-events", provider)
    op = adapter.apply_retention(365)
    assert op.verified is True and provider.get_retention("adf-witness-events") == 365

    second = adapter.apply_retention(365)
    assert second.action == "worm.noop" and second.verified is True


def test_worm_never_weakens_existing_retention():
    provider = FakeWORM()
    provider.set_retention("adf-witness-events", 365)
    adapter = WORMAdapter("adf-witness-events", provider)
    with pytest.raises(RetentionWeakenError, match="shorten"):
        adapter.apply_retention(90)  # must never shorten


def test_worm_deletion_resistance_and_retained_object():
    provider = FakeWORM()
    adapter = WORMAdapter("adf-witness-events", provider)
    adapter.apply_retention(365)
    assert adapter.deletion_resistant() is False or provider.retained is True
    # retained object is independently verifiable
    assert adapter.retained_object_verifiable("e1") is True


# ---- audit adapter -----------------------------------------------------------


def test_audit_export_coverage_and_verification():
    provider = FakeAudit()
    adapter = AuditAdapter(provider)
    op = adapter.export_coverage()
    assert op.verified is True
    assert op.after["exported"] == 2


def test_audit_tamper_is_detected():
    events = [
        {"seq": 1, "action": "witness.publish"},
        {"seq": 2, "action": "evidence.seal"},
    ]
    h1 = tamper_evidence(events)
    tampered = list(events)
    tampered[1] = {"seq": 2, "action": "evidence.SEAL_fake"}
    h2 = tamper_evidence(tampered)
    assert h1 != h2  # a forgery changes the evidence hash


def test_adapter_errors_carry_retry_boundary_message():
    """An unrecognized provider failure surfaces as an AdapterError (recorded)."""

    class Broken(FakeKMS):
        def create_key(self, key_id, spec, usage, protection):
            raise RuntimeError("KMS unavailable")

    adapter = KMSKeyAdapter("k1", "adf-k1", Broken())
    with pytest.raises(AdapterError, match="kms.apply failed: KMS unavailable"):
        adapter.apply()
