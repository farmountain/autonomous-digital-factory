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
