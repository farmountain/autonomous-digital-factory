"""Verifier contract (W4-V1).

Inputs are the frozen specification and a serialized candidate plan plus the
digests the planner claimed. Nothing else: no planner objects, no control-plane
state, no ledger. Outputs are structured issues, never exceptions.
"""

from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field

VERIFIER_VERSION = "1.0.0"


def canonical_digest(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class VerifierIssue(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    message: str
    requirement_id: str | None = None
    criterion_id: str | None = None
    task_id: str | None = None

    def identity(self) -> tuple:
        return (self.code, self.requirement_id, self.criterion_id, self.task_id)


class VerifierRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    specification: dict
    plan: dict
    plan_digest: str | None = None
    spec_digest: str | None = None


class VerifierResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    ok: bool
    issues: tuple[VerifierIssue, ...] = ()
    checks_run: tuple[str, ...] = ()
    plan_digest: str | None = None
    spec_digest: str | None = None
    verifier_version: str = Field(default=VERIFIER_VERSION)

    def codes(self) -> tuple[str, ...]:
        return tuple(item.code for item in self.issues)
