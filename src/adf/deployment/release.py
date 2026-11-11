"""Release gate: default deny until every mandatory component has evidence.

    ReleaseAllowed = Q and S and T and E and A and R

Each component carries the evidence reference that proves it; a component with
no evidence is a denial, not an assumption. Authorization must also bind to the
exact artifact digest, environment and scope.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Component(StrEnum):
    QUALITY = "Q"
    SECURITY = "S"
    TESTS = "T"
    EVIDENCE = "E"
    AUTHORIZATION = "A"
    ROLLBACK = "R"


@dataclass(frozen=True)
class GateEvidence:
    component: Component
    passed: bool
    evidence_ref: str = ""

    def __post_init__(self) -> None:
        if self.passed and not self.evidence_ref:
            raise ValueError(
                f"{self.component.value}: passing gate needs evidence",
            )


@dataclass(frozen=True)
class ReleaseAuthorization:
    subject: str
    artifact_digest: str
    environment: str
    scope: str
    policy_version: str
    identity_kind: str = "SERVICE"

    def binds(self, candidate) -> bool:
        return (
            self.artifact_digest == candidate.artifact_digest
            and self.environment == candidate.environment
            and self.scope == candidate.scope
            and self.policy_version == candidate.policy_version
        )


@dataclass(frozen=True)
class ReleaseDecision:
    allowed: bool
    reasons: tuple[str, ...]
    artifact_digest: str
    environment: str

    def as_event(self) -> dict:
        return {
            "event": "release.decision",
            "allowed": self.allowed,
            "reasons": list(self.reasons),
            "artifact_digest": self.artifact_digest,
            "environment": self.environment,
        }


@dataclass
class ReleaseGate:
    required: tuple[Component, ...] = tuple(Component)

    def evaluate(
        self,
        candidate,
        evidence: tuple[GateEvidence, ...],
        authorization: ReleaseAuthorization | None = None,
    ) -> ReleaseDecision:
        reasons: list[str] = []
        provided = {item.component: item for item in evidence}

        for component in self.required:
            if component is Component.AUTHORIZATION:
                continue  # evaluated from the authorization object below

            item = provided.get(component)
            if item is None:
                reasons.append(f"missing gate: {component.value}")
            elif not item.passed:
                reasons.append(f"failed gate: {component.value}")

        if authorization is None:
            reasons.append("no release authorization")
        else:
            if not authorization.binds(candidate):
                reasons.append(
                    "authorization does not bind this artefact/environment/scope"
                )
            if authorization.identity_kind != "SERVICE":
                reasons.append("release identity must be a service identity")

        return ReleaseDecision(
            allowed=not reasons,
            reasons=tuple(reasons),
            artifact_digest=candidate.artifact_digest,
            environment=candidate.environment,
        )
