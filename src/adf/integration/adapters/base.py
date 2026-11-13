"""B-EXT-1 Deployment Readiness — adapter base contract (offline).

The premise: KMS asymmetric keys, WORM retention and audit export are NOT
Terraform-manageable on BytePlus (verified in PROVIDER_COVERAGE.md). They must be
managed by first-class, versioned infrastructure COMPONENTS (adapters), not
invisible post-Terraform scripts.

This module defines the adapter contract every adapter implements. The contract
is what the Deployment Readiness Review and the offline test suite exercise:

  desired_config()        -> the intended state, as a plain dict (idempotency key)
  current_state()         -> what the provider ACTUALLY has right now
  apply()                 -> idempotent create/update toward desired_config()
  verify_after_apply()    -> independent post-operation check of real state
  revoke / delete guard   -> explicit, guarded destruction (never implicit)
  audit trail             -> every operation recorded, tamper-evident

An adapter NEVER silently weakens a trust control (e.g. shortens a WORM
retention). That is an explicit invariant enforced in code.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class AdapterError(Exception):
    """Any adapter failure; message is surfaced to the operator."""


class RetentionWeakenError(AdapterError):
    """Raised when an apply would weaken or shorten an existing retention."""


class DeleteGuardError(AdapterError):
    """Raised when a guarded delete is attempted without an explicit consent token."""


@dataclass
class Operation:
    """One adapter operation, recorded to the audit trail."""

    id: str
    action: str  # e.g. "kms.create", "worm.apply_retention", "audit.export"
    target: str
    before: dict = field(default_factory=dict)
    after: dict = field(default_factory=dict)
    errors: tuple[str, ...] = ()
    verified: bool = False

    def to_audit(self) -> dict:
        return {
            "id": self.id,
            "action": self.action,
            "target": self.target,
            "before": self.before,
            "after": self.after,
            "errors": list(self.errors),
            "verified": self.verified,
        }
