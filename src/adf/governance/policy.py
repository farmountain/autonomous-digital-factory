"""Policy decisions bound to principal, tenant, environment and action.

Rules:
- deny by default;
- a principal's tenant must match the resource tenant;
- if the policy source cannot be read, deny (fail closed);
- the engine never mutates the policy from agent input.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol


class PrincipalKind(StrEnum):
    HUMAN = "HUMAN"
    SERVICE = "SERVICE"
    AGENT = "AGENT"


@dataclass(frozen=True)
class Principal:
    subject: str
    kind: PrincipalKind
    tenant: str
    roles: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if not self.subject or not self.tenant:
            raise ValueError("principal requires subject and tenant.")


@dataclass(frozen=True)
class Resource:
    kind: str
    identifier: str
    tenant: str


class PolicyUnavailable(RuntimeError):
    """Raised by a policy source that cannot answer; the engine denies."""


class PolicySource(Protocol):
    version: str

    def allows(self, role: str, action: str, resource_kind: str) -> bool: ...


@dataclass
class StaticPolicy:
    """In-memory policy loaded from configuration, never from content."""

    rules: dict[str, frozenset[str]] = field(default_factory=dict)
    version: str = "policy-2026-11"

    def allows(self, role: str, action: str, resource_kind: str) -> bool:
        key = f"{role}:{action}:{resource_kind}"
        return key in self.rules.get("allow", frozenset())


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str
    policy_version: str
    subject: str
    tenant: str
    action: str

    def as_event(self) -> dict:
        return {
            "event": "security.policy_decision",
            "allowed": self.allowed,
            "reason": self.reason,
            "policy_version": self.policy_version,
            "subject": self.subject,
            "tenant": self.tenant,
            "action": self.action,
        }


@dataclass
class PolicyEngine:
    source: PolicySource
    environment: str = "local"

    def decide(
        self,
        principal: Principal,
        action: str,
        resource: Resource,
        *,
        environment: str | None = None,
    ) -> PolicyDecision:
        target_environment = environment or self.environment
        version = getattr(self.source, "version", "unknown")

        def deny(reason: str) -> PolicyDecision:
            return PolicyDecision(
                False, reason, version, principal.subject, principal.tenant, action
            )

        if principal.tenant != resource.tenant:
            return deny("cross-tenant access denied")

        if target_environment not in {"local", "staging", "production"}:
            return deny(f"unknown environment: {target_environment}")

        try:
            allowed = any(
                self.source.allows(role, action, resource.kind)
                for role in sorted(principal.roles)
            )
        except Exception as error:  # noqa: BLE001 - fail closed by design
            return deny(f"policy unavailable: {type(error).__name__}")

        if not allowed:
            return deny("no role grants this action")

        return PolicyDecision(
            True,
            "allowed by policy",
            version,
            principal.subject,
            principal.tenant,
            action,
        )
