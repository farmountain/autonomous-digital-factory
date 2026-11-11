"""External effect lifecycle and reconciliation (W4-V5).

    REQUESTED -> SUBMITTED -> PROVIDER_ACKNOWLEDGED -> RECONCILED -> VERIFIED
    SUBMITTED -> OUTCOME_UNKNOWN -> RECONCILIATION_REQUIRED
    any -> FAILED

ACKNOWLEDGED is not business success. Only provider evidence (query, later
independent verification) proves the effect exists. On timeout the executor
queries first: executed -> reconcile, not-executed -> retry within budget,
unknown/unavailable -> stop and require a human.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from adf.control.ledger import EffectLedger, idempotency_key
from adf.control.provider import (
    ProviderConflict,
    ProviderReceipt,
    ProviderUnavailable,
    QueryState,
    SubmitStatus,
    request_fingerprint,
)


class EffectState(StrEnum):
    REQUESTED = "REQUESTED"
    SUBMITTED = "SUBMITTED"
    PROVIDER_ACKNOWLEDGED = "PROVIDER_ACKNOWLEDGED"
    RECONCILED = "RECONCILED"
    VERIFIED = "VERIFIED"
    OUTCOME_UNKNOWN = "OUTCOME_UNKNOWN"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED"
    FAILED = "FAILED"


ALLOWED = {
    EffectState.REQUESTED: {EffectState.SUBMITTED, EffectState.FAILED},
    EffectState.SUBMITTED: {
        EffectState.PROVIDER_ACKNOWLEDGED,
        EffectState.RECONCILED,
        EffectState.OUTCOME_UNKNOWN,
        EffectState.FAILED,
    },
    EffectState.PROVIDER_ACKNOWLEDGED: {
        EffectState.RECONCILED,
        EffectState.OUTCOME_UNKNOWN,
        EffectState.FAILED,
    },
    EffectState.RECONCILED: {EffectState.VERIFIED, EffectState.FAILED},
    EffectState.OUTCOME_UNKNOWN: {
        EffectState.RECONCILED,
        EffectState.RECONCILIATION_REQUIRED,
        EffectState.FAILED,
    },
    EffectState.RECONCILIATION_REQUIRED: {EffectState.RECONCILED, EffectState.FAILED},
    EffectState.VERIFIED: set(),
    EffectState.FAILED: set(),
}

UNSAFE_TERMINAL = {EffectState.OUTCOME_UNKNOWN, EffectState.RECONCILIATION_REQUIRED}


class IllegalEffectTransition(Exception):
    pass


class EffectRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str
    run_id: str
    task_id: str
    plan_digest: str
    fingerprint: str
    state: EffectState = EffectState.REQUESTED
    provider_ref: str | None = None
    attempts: int = 0
    detail: str = ""

    def move(self, target: EffectState, detail: str = "") -> EffectRecord:
        if target not in ALLOWED[self.state]:
            raise IllegalEffectTransition(f"{self.state} -> {target} is not allowed")
        return self.model_copy(update={"state": target, "detail": detail})


class EffectExecutor:
    def __init__(self, provider, ledger: EffectLedger, max_retries: int = 1) -> None:
        self.provider = provider
        self.ledger = ledger
        self.max_retries = max_retries

    def _persist(self, record: EffectRecord, reason: str) -> None:
        self.ledger.save_effect(record)
        self.ledger.append_effect_transition(record.key, record.state.value, reason)

    def _submit(
        self, record: EffectRecord, payload: dict
    ) -> tuple[EffectRecord, ProviderReceipt | None]:
        if record.state is EffectState.REQUESTED:
            record = record.move(EffectState.SUBMITTED, "request sent")
            self._persist(record, "request sent")

        try:
            receipt = self.provider.submit(record.key, record.fingerprint, payload)
        except ProviderConflict as error:
            # A key conflict proves only "do not resubmit". The provider knows
            # the key, so it may already have applied the effect: escalate, do
            # not report a clean failure.
            escalated = self._escalate(record, f"key conflict: {error}")
            return escalated, None
        except ProviderUnavailable as error:
            unknown = record.move(
                EffectState.OUTCOME_UNKNOWN, f"submit path unavailable: {error}"
            )
            self._persist(unknown, "submit failed without evidence")
            return unknown, None

        return record.model_copy(update={"attempts": record.attempts + 1}), receipt

    def _escalate(self, record: EffectRecord, detail: str) -> EffectRecord:
        if record.state is EffectState.RECONCILIATION_REQUIRED:
            return record

        unknown = record.move(EffectState.OUTCOME_UNKNOWN, detail)
        self._persist(unknown, "outcome unknown")
        required = unknown.move(
            EffectState.RECONCILIATION_REQUIRED, "manual reconciliation required"
        )
        self._persist(required, "escalated")
        return required

    def _confirm(self, record: EffectRecord, provider_ref: str | None) -> EffectRecord:
        reconciled = record.move(EffectState.RECONCILED, "provider reports executed")
        reconciled = reconciled.model_copy(update={"provider_ref": provider_ref})
        self._persist(reconciled, "reconciled from provider evidence")
        return reconciled

    def mark_verified(self, run_id: str, task_id: str, plan_digest: str) -> None:
        key = idempotency_key(run_id, task_id, plan_digest)
        stored = self.ledger.get_effect(key)

        if stored is None:
            return

        record = EffectRecord(**stored)

        if record.state is EffectState.RECONCILED:
            verified = record.move(EffectState.VERIFIED, "independently verified")
            self._persist(verified, "verified against provider state")

    def execute(
        self, run_id: str, task_id: str, plan_digest: str, payload: dict
    ) -> EffectRecord:
        key = idempotency_key(run_id, task_id, plan_digest)
        fingerprint = request_fingerprint(payload)
        stored = self.ledger.get_effect(key)

        if stored is not None and stored["state"] in {
            EffectState.VERIFIED.value,
            EffectState.RECONCILED.value,
        }:
            return EffectRecord(**stored)

        record = (
            EffectRecord(**stored)
            if stored is not None
            else EffectRecord(
                key=key,
                run_id=run_id,
                task_id=task_id,
                plan_digest=plan_digest,
                fingerprint=fingerprint,
            )
        )

        if record.state in {
            EffectState.OUTCOME_UNKNOWN,
            EffectState.RECONCILIATION_REQUIRED,
        }:
            return self._reconcile(record)

        for _ in range(self.max_retries + 1):
            record, receipt = self._submit(record, payload)

            if record.state is EffectState.FAILED:
                return record

            if record.state is EffectState.OUTCOME_UNKNOWN:
                required = record.move(
                    EffectState.RECONCILIATION_REQUIRED,
                    "submit failed without evidence",
                )
                self._persist(required, "escalated after failed submit")
                return required

            if receipt is not None and receipt.status is SubmitStatus.ACKNOWLEDGED:
                record = record.move(
                    EffectState.PROVIDER_ACKNOWLEDGED, receipt.detail or "acknowledged"
                )
                record = record.model_copy(
                    update={"provider_ref": receipt.provider_ref}
                )
                self._persist(record, "provider acknowledged the request")
                return self._reconcile(record)

            if receipt is not None and receipt.status is SubmitStatus.REJECTED:
                failed = record.move(EffectState.FAILED, receipt.detail or "rejected")
                self._persist(failed, "provider rejected the request")
                return failed

            # TIMEOUT / UNKNOWN: ask the provider before doing anything else.
            record, retry_allowed = self._timeout_decision(record)

            if not retry_allowed:
                return record

        failed = record.move(EffectState.FAILED, "retry budget exhausted")
        self._persist(failed, "retry budget exhausted")
        return failed

    def _timeout_decision(self, record: EffectRecord) -> tuple[EffectRecord, bool]:
        """Return (record, retry_allowed). Never retry without evidence."""
        if not self.provider.capabilities.supports_outcome_query:
            return self._escalate(
                record, "provider does not support outcome queries"
            ), False

        try:
            state = self.provider.query(record.key)
        except ProviderUnavailable as error:
            return self._escalate(record, f"query unavailable: {error}"), False

        if state.state is QueryState.EXECUTED:
            return self._confirm(record, state.provider_ref), False

        if state.state is QueryState.UNKNOWN:
            return self._escalate(record, "provider cannot decide"), False

        # NOT_EXECUTED: retry within the budget.
        return record, True

    def _reconcile(self, record: EffectRecord) -> EffectRecord:
        if not self.provider.capabilities.supports_outcome_query:
            return self._escalate(record, "provider does not support outcome queries")

        try:
            state = self.provider.query(record.key)
        except ProviderUnavailable as error:
            return self._escalate(record, f"query unavailable: {error}")

        if state.state is QueryState.EXECUTED:
            return self._confirm(record, state.provider_ref)

        if state.state is QueryState.NOT_EXECUTED:
            failed = record.move(EffectState.FAILED, "acknowledged but not executed")
            self._persist(failed, "provider inconsistency")
            return failed

        return self._escalate(record, "provider cannot decide")


class EffectVerifier:
    """Independent check of provider business state (V5-11)."""

    def __init__(self, provider, ledger: EffectLedger) -> None:
        self.provider = provider
        self.ledger = ledger

    def verify(self, run_id: str, task_id: str, plan_digest: str) -> dict:
        key = idempotency_key(run_id, task_id, plan_digest)
        stored = self.ledger.get_effect(key)

        try:
            state = self.provider.query(key)
        except ProviderUnavailable as error:
            return {
                "task_id": task_id,
                "verified": False,
                "reason": f"provider unavailable: {error}",
            }

        if state.state is not QueryState.EXECUTED:
            return {
                "task_id": task_id,
                "verified": False,
                "reason": f"provider state {state.state.value}",
            }

        if stored is not None and state.fingerprint != stored["fingerprint"]:
            return {
                "task_id": task_id,
                "verified": False,
                "reason": "fingerprint mismatch",
            }

        return {"task_id": task_id, "verified": True, "reason": "executed"}
