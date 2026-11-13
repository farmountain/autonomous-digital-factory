"""B-EXT-1 Deployment Readiness — KMS asymmetric-key adapter (offline contract).

BytePlus KMS asymmetric keys (K1..K4) are NOT Terraform-manageable (verified).
This adapter is the first-class component that creates/verifies them via the
BytePlus KMS open API. In the offline readiness suite it runs against a FAKE
provider that emulates the KMS API exactly, so the adapter's idempotency,
verification and isolation logic is testable WITHOUT any real cloud account.

Provider interface expected (so the real BytePlus KMS API can be swapped in at
provisioning without touching adapter logic):
    provider.create_key(spec, usage, protection) -> key_meta
    provider.get_key(key_id) -> key_meta | None
    provider.sign(key_id, data) -> signature
    provider.verify(key_id, data, signature) -> bool
    provider.delete_key(key_id)
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Protocol

from adf.integration.adapters.base import (
    AdapterError,
    DeleteGuardError,
    Operation,
)


class KMSProvider(Protocol):
    """Interface the BytePlus KMS (or an offline fake) must satisfy."""

    def create_key(
        self, key_id: str, spec: str, usage: str, protection: str
    ) -> dict: ...

    def get_key(self, key_id: str) -> dict | None: ...

    def sign(self, key_id: str, data: bytes) -> bytes: ...

    def verify(self, key_id: str, data: bytes, signature: bytes) -> bool: ...

    def delete_key(self, key_id: str) -> None: ...


# K1..K4 logical separation (unchanged from design)
KEY_PLAN = {
    "k1": {"spec": "RSA_3072", "usage": "SIGN_VERIFY", "owner": "witness"},
    "k2": {"spec": "RSA_3072", "usage": "SIGN_VERIFY", "owner": "authorization"},
    "k3": {"spec": "RSA_3072", "usage": "SIGN_VERIFY", "owner": "sealing"},
    "k4": {"spec": "EC_P384", "usage": "SIGN_VERIFY", "owner": "verifier"},
}


@dataclass
class KMSKeyAdapter:
    """Manages one asymmetric signing key with idempotent, verifiable apply."""

    key_slot: str  # k1..k4
    key_id: str
    provider: KMSProvider  # real BytePlus KMS at provisioning / offline fake here
    consent_token: str = ""  # required for delete; empty = delete forbidden

    def desired_config(self) -> dict:
        return dict(KEY_PLAN[self.key_slot])

    def current_state(self) -> dict | None:
        return self.provider.get_key(self.key_id)

    def apply(self) -> Operation:
        op = Operation(
            id=secrets.token_hex(6),
            action="kms.create",
            target=self.key_id,
            before=self.current_state() or {},
            after={},
        )
        try:
            cfg = self.desired_config()
            existing = self.current_state()
            if existing is not None:
                # Idempotent: if a compatible key already exists, do NOT recreate
                if (
                    existing.get("spec") == cfg["spec"]
                    and existing.get("usage") == cfg["usage"]
                ):
                    op.after = existing
                    op.verified = True
                    op.action = "kms.noop"  # idempotent: no change needed
                    return op
                raise AdapterError(
                    f"key {self.key_id} exists with different spec/usage; refusing to "
                    f"re-roll a signing key (would break signatures)"
                )
            meta = self.provider.create_key(
                key_id=self.key_id,
                spec=cfg["spec"],
                usage=cfg["usage"],
                protection="SOFTWARE",
            )
            op.after = meta
            op.verified = self.verify_after_apply()
            return op
        except AdapterError:
            raise
        except Exception as exc:  # retry boundary: surface + record
            op.errors = (str(exc),)
            raise AdapterError(f"kms.apply failed: {exc}") from exc

    def verify_after_apply(self) -> bool:
        """Independent post-operation check: read metadata + sign/verify round-trip."""
        state = self.current_state()
        if state is None:
            return False
        cfg = self.desired_config()
        if state.get("spec") != cfg["spec"] or state.get("usage") != cfg["usage"]:
            return False
        if state.get("usage") != "SIGN_VERIFY":
            return False  # a non-signing key cannot do the signature job
        # sign/verify round-trip against the KEY identity (not the config)
        probe = b"adf-kms-adapter-verification"
        sig = self.provider.sign(self.key_id, probe)
        return self.provider.verify(self.key_id, probe, sig)

    def delete(self) -> Operation:
        """Guarded delete: requires an explicit consent token, else refused."""
        op = Operation(id=secrets.token_hex(6), action="kms.delete", target=self.key_id)
        if not self.consent_token:
            raise DeleteGuardError(
                f"delete of {self.key_id} requires an explicit consent token"
            )
        self.provider.delete_key(self.key_id)
        op.after = {"deleted": True}
        op.verified = self.current_state() is None
        return op


def isolation_holds(adapters: dict[str, KMSKeyAdapter]) -> bool:
    """Invariant I3: the verifier trust anchor (K4) must NOT be operable by the
    identity that controls the witness producer (K1). In the offline readiness we
    assert the adapters have distinct guards — a real deployment enforces this in
    the KMS key policy / IAM delegation."""
    k1 = adapters["k1"]
    k4 = adapters["k4"]
    if k1.key_id == k4.key_id:
        return False
    # distinct custody tokens imply separate operators (else the same identity
    # controls both witness and verifier anchor)
    return k1.consent_token != k4.consent_token
