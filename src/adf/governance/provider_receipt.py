"""S13-R3 v3.1 Phase A slice: provider-signed receipt integration (V3.1-3).

A provider receipt binds request-id + model snapshot + completion hash. In production
this is a provider-signed corpus; offline we simulate the signature with an
administered key so the verification logic is exercised deterministically. A
confirmatory claim requires a valid receipt (A10 hard gate in claims_gate).
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderReceipt:
    request_id: str
    model_snapshot: str
    completion_hash: str
    signature: str


def _sign(request_id, model_snapshot, completion_hash, secret: bytes) -> str:
    payload = f"{request_id}|{model_snapshot}|{completion_hash}".encode()
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def issue(
    request_id: str, model_snapshot: str, completion_raw: bytes, secret: bytes
) -> ProviderReceipt:
    completion_hash = hashlib.sha256(completion_raw).hexdigest()
    return ProviderReceipt(
        request_id,
        model_snapshot,
        completion_hash,
        _sign(request_id, model_snapshot, completion_hash, secret),
    )


def verify(receipt: ProviderReceipt, secret: bytes) -> bool:
    expected = _sign(
        receipt.request_id, receipt.model_snapshot, receipt.completion_hash, secret
    )
    return hmac.compare_digest(expected, receipt.signature)


def bindings_match(
    receipt: ProviderReceipt, completion_raw: bytes, request_id: str
) -> bool:
    """Check the receipt's request-id and completion hash match a captured response."""
    return (
        receipt.request_id == request_id
        and receipt.completion_hash == hashlib.sha256(completion_raw).hexdigest()
    )


# ---------------------------------------------------------------------------
# Slice 2A: CAPTURED-meta binding + INDEPENDENT A10 verification (V3.1-3).
#
# The single call in the hot path is `independent_verify_captured`. It must not
# trust the caller to assert "a receipt exists"; it reconstructs the receipt
# from the stored CAPTURED meta, RECOMPUTES the completion hash from the stored
# raw bytes, and verifies the signature over that recomputed triple. A
# fabricated-but-consistent store (chain-correct, count-matching) whose rows carry
# no valid receipt therefore fails closed and can yield at most a LEGACY claim.
# ---------------------------------------------------------------------------

PROVIDER_NOT_PRODUCED = "unmodified since capture; NOT provider-produced"


@dataclass(frozen=True)
class ReceiptVerdict:
    """Independent A10 verdict over one CAPTURED row's meta + raw bytes."""

    valid: bool
    signature_ok: bool
    unmodified: bool
    reasons: tuple[str, ...]


CAPTURED_RECEIPT_KEY = "provider_receipt"


def captured_meta_with_receipt(receipt: ProviderReceipt, **meta: object) -> dict:
    """Embed the receipt into a CAPTURED meta dict so it persists with the row."""
    return {
        CAPTURED_RECEIPT_KEY: {
            "request_id": receipt.request_id,
            "model_snapshot": receipt.model_snapshot,
            "completion_hash": receipt.completion_hash,
            "signature": receipt.signature,
        },
        **meta,
    }


def receipt_from_meta(meta: dict) -> ProviderReceipt | None:
    """Reconstruct a receipt from stored CAPTURED meta; None when absent/malformed."""
    raw = meta.get(CAPTURED_RECEIPT_KEY)
    if not isinstance(raw, dict):
        return None
    try:
        return ProviderReceipt(
            request_id=raw["request_id"],
            model_snapshot=raw["model_snapshot"],
            completion_hash=raw["completion_hash"],
            signature=raw["signature"],
        )
    except KeyError:
        return None


def independent_verify_captured(
    meta: dict, completion_raw: bytes, secret: bytes
) -> ReceiptVerdict:
    """Independent A10 check: recompute the hash from raw bytes, verify signature.

    Neither the caller's assertion nor the stored completion_hash is trusted as
    evidence of provider-production: both are re-derived from the raw bytes and
    the provider secret. Fail-closed on signature, binding or presence.
    """
    receipt = receipt_from_meta(meta)
    if receipt is None:
        return ReceiptVerdict(
            valid=False,
            signature_ok=False,
            unmodified=False,
            reasons=(PROVIDER_NOT_PRODUCED,),
        )

    recomputed = hashlib.sha256(completion_raw).hexdigest()
    if receipt.completion_hash != recomputed:
        return ReceiptVerdict(
            valid=False,
            signature_ok=False,
            unmodified=False,
            reasons=("stored completion hash does not match captured bytes",),
        )

    expected = _sign(receipt.request_id, receipt.model_snapshot, recomputed, secret)
    if not hmac.compare_digest(expected, receipt.signature):
        return ReceiptVerdict(
            valid=False,
            signature_ok=False,
            unmodified=True,
            reasons=("provider signature does not verify over recomputed triple",),
        )

    return ReceiptVerdict(valid=True, signature_ok=True, unmodified=True, reasons=())
