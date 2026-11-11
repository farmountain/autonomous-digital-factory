"""Failure injection for external providers (W4-V5).

Each mode models a real distributed failure, not a generic error:

    TIMEOUT_AFTER_COMMIT   provider applied the effect, the response was lost
    TIMEOUT_BEFORE_COMMIT  request never reached the provider
    ACK_LOST               same as after-commit, named for the client's view
    QUERY_UNAVAILABLE      outcomes cannot be queried right now
    QUERY_UNKNOWN          provider cannot say whether it executed
    KEY_EXPIRED            idempotency key is too old to trust
    DUPLICATE_ACK          provider keeps acknowledging the same request
"""

from __future__ import annotations

from enum import StrEnum

from adf.control.provider import (
    ExternalProvider,
    ProviderConflict,
    ProviderReceipt,
    ProviderState,
    ProviderUnavailable,
    QueryState,
    SubmitStatus,
)


class FaultMode(StrEnum):
    NONE = "NONE"
    TIMEOUT_AFTER_COMMIT = "TIMEOUT_AFTER_COMMIT"
    TIMEOUT_BEFORE_COMMIT = "TIMEOUT_BEFORE_COMMIT"
    ACK_LOST = "ACK_LOST"
    QUERY_UNAVAILABLE = "QUERY_UNAVAILABLE"
    QUERY_UNKNOWN = "QUERY_UNKNOWN"
    KEY_EXPIRED = "KEY_EXPIRED"
    DUPLICATE_ACK = "DUPLICATE_ACK"


class FaultyProvider:
    def __init__(
        self, inner: ExternalProvider, mode: FaultMode = FaultMode.NONE
    ) -> None:
        self.inner = inner
        self.mode = mode
        self.name = f"{inner.name}+{mode.value}"
        self.capabilities = inner.capabilities
        self.submit_calls = 0
        self.query_calls = 0
        self.late_responses: list[ProviderReceipt] = []

    def submit(self, key: str, fingerprint: str, payload: dict) -> ProviderReceipt:
        self.submit_calls += 1

        if self.mode is FaultMode.KEY_EXPIRED:
            raise ProviderConflict("idempotency key expired")

        if self.mode is FaultMode.TIMEOUT_BEFORE_COMMIT:
            return ProviderReceipt(
                status=SubmitStatus.TIMEOUT,
                fingerprint=fingerprint,
                detail="response lost before the provider accepted the request",
            )

        if self.mode in {
            FaultMode.TIMEOUT_AFTER_COMMIT,
            FaultMode.ACK_LOST,
            FaultMode.DUPLICATE_ACK,
        }:
            receipt = self.inner.submit(key, fingerprint, payload)

            if self.mode is FaultMode.DUPLICATE_ACK:
                return receipt

            self.late_responses.append(receipt)
            return ProviderReceipt(
                status=SubmitStatus.TIMEOUT,
                fingerprint=fingerprint,
                detail=(
                    f"effect applied ({receipt.provider_ref}) but the response was lost"
                ),
            )

        return self.inner.submit(key, fingerprint, payload)

    def query(self, key: str) -> ProviderState:
        self.query_calls += 1

        if self.mode is FaultMode.QUERY_UNAVAILABLE:
            raise ProviderUnavailable("query endpoint unavailable")

        if self.mode is FaultMode.KEY_EXPIRED:
            raise ProviderUnavailable("outcome query no longer available for this key")

        if self.mode is FaultMode.QUERY_UNKNOWN:
            return ProviderState(
                state=QueryState.UNKNOWN, detail="provider cannot decide"
            )

        return self.inner.query(key)
