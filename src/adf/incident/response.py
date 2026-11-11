"""Incident severity, containment and postmortem.

Containment actions require an explicit authorization decision and must preserve
forensic evidence before revoking anything. A containment action that deletes
logs is refused.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Severity(StrEnum):
    SEV1 = "SEV-1"
    SEV2 = "SEV-2"
    SEV3 = "SEV-3"
    SEV4 = "SEV-4"


SIGNAL_SEVERITY = {
    "secret_leak": Severity.SEV1,
    "unauthorized_production_operation": Severity.SEV1,
    "evidence_tampering": Severity.SEV1,
    "widespread_workflow_failure": Severity.SEV2,
    "budget_exhaustion": Severity.SEV2,
    "repeated_replanning": Severity.SEV2,
    "single_workflow_failure": Severity.SEV3,
    "dependency_degraded": Severity.SEV3,
    "cosmetic_defect": Severity.SEV4,
}


@dataclass(frozen=True)
class Incident:
    incident_id: str
    signal: str
    summary: str
    detected_by: str

    @property
    def severity(self) -> Severity:
        return SIGNAL_SEVERITY.get(self.signal, Severity.SEV3)


@dataclass(frozen=True)
class ContainmentAction:
    action: str
    authorized_by: str
    preserves_evidence: bool = True
    destroys_evidence: bool = False

    def __post_init__(self) -> None:
        if not self.authorized_by:
            raise ValueError("containment requires an explicit authorization.")
        if self.destroys_evidence:
            raise ValueError("containment must preserve forensic evidence.")


@dataclass
class Containment:
    actions: list[ContainmentAction] = field(default_factory=list)
    revoked_credentials: list[str] = field(default_factory=list)

    def apply(self, action: ContainmentAction) -> None:
        if not action.preserves_evidence:
            raise ValueError("containment action must preserve evidence.")
        self.actions.append(action)
        if "revoke" in action.action.lower():
            self.revoked_credentials.append(action.action)

    def report(self) -> dict:
        return {
            "actions": [action.action for action in self.actions],
            "revoked": list(self.revoked_credentials),
            "evidence_preserved": all(a.preserves_evidence for a in self.actions),
        }


@dataclass(frozen=True)
class Postmortem:
    incident_id: str
    severity: str
    timeline: tuple[str, ...]
    root_cause: str
    contributing_factors: tuple[str, ...]
    affected_tenants: tuple[str, ...]
    affected_workflows: tuple[str, ...]
    corrective_actions: tuple[str, ...]
    owner: str

    def validate(self) -> dict:
        problems = []
        if not self.root_cause:
            problems.append("root cause missing")
        if not self.corrective_actions:
            problems.append("no corrective actions")
        if not self.owner:
            problems.append("no owner")
        if not self.timeline:
            problems.append("no timeline")
        return {"complete": not problems, "problems": problems}
