"""Least-privilege tool permissions.

Default deny. A role is an execution identity, not a claim made by a model: the
guard is called by the platform around a tool invocation, and it never reads
permissions from repository content, prompts or tool output.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Role(StrEnum):
    PLANNER = "PLANNER"
    IMPLEMENTER = "IMPLEMENTER"
    VERIFIER = "VERIFIER"
    RELEASE = "RELEASE"


# tool -> action -> roles allowed. Anything absent is denied.
MATRIX: dict[str, dict[str, frozenset[Role]]] = {
    "repo": {
        "read": frozenset(
            {Role.PLANNER, Role.IMPLEMENTER, Role.VERIFIER, Role.RELEASE}
        ),
        "write": frozenset({Role.IMPLEMENTER}),
        "delete": frozenset(),
    },
    "shell": {
        "exec": frozenset({Role.IMPLEMENTER}),
    },
    "test": {
        "run": frozenset({Role.IMPLEMENTER, Role.VERIFIER, Role.RELEASE}),
    },
    "effect": {
        "submit": frozenset({Role.IMPLEMENTER}),
        "reconcile": frozenset({Role.IMPLEMENTER, Role.VERIFIER}),
    },
    "approval": {
        "grant": frozenset({Role.RELEASE}),
        "revoke": frozenset({Role.RELEASE}),
    },
    "release": {
        "deploy": frozenset({Role.RELEASE}),
        "rollback": frozenset({Role.RELEASE}),
    },
    "secret": {
        "read": frozenset(),  # no agent role reads secrets directly
    },
}

DENIED_PATHS = (".env", ".ssh", "id_rsa", "id_ed25519", "secrets", "credentials")


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str
    role: Role
    tool: str
    action: str

    def as_event(self) -> dict:
        return {
            "event": "security.tool_denied"
            if not self.allowed
            else "security.tool_allowed",
            "role": self.role.value,
            "tool": self.tool,
            "action": self.action,
            "reason": self.reason,
        }


def authorize(role: Role, tool: str, action: str, resource: str = "") -> Decision:
    """Grant only what the matrix allows and only on non-secret paths."""

    resource_lower = resource.lower()

    if any(marker in resource_lower for marker in DENIED_PATHS):
        return Decision(
            False,
            "resource is outside the allowed filesystem scope",
            role,
            tool,
            action,
        )

    actions = MATRIX.get(tool)
    if actions is None:
        return Decision(False, f"unknown tool: {tool}", role, tool, action)

    allowed_roles = actions.get(action)
    if allowed_roles is None:
        return Decision(
            False, f"unknown action {action} for tool {tool}", role, tool, action
        )

    if role not in allowed_roles:
        return Decision(
            False, f"role {role.value} may not {action} {tool}", role, tool, action
        )

    return Decision(True, "permitted by policy", role, tool, action)
