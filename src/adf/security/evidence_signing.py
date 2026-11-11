"""Symmetric signing fixture for evidence integrity tests.

This is an HMAC with a local key: it detects modification by anyone without the
key, and it proves nothing about identity or origin. Production signing requires
asymmetric keys held outside the agent runtime; that is not implemented.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass


class SignatureError(RuntimeError):
    pass


@dataclass(frozen=True)
class Signer:
    key: bytes
    key_id: str = "local-test-key"

    def __post_init__(self) -> None:
        if len(self.key) < 16:
            raise ValueError("signing key must be at least 16 bytes.")

    def sign(self, payload: bytes) -> str:
        return hmac.new(self.key, payload, hashlib.sha256).hexdigest()

    def verify(self, payload: bytes, signature: str) -> None:
        if not hmac.compare_digest(self.sign(payload), signature):
            raise SignatureError("signature does not match payload")
