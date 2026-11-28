"""Tenant / project domain model and trusted tenant context (W7-D1).

Tenant identity is derived from a verified identity assertion, never from a
value the agent supplies in a request. The registry enforces the hierarchy
Organization -> Tenant -> Project -> Workflow.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


class TenantIsolationError(PermissionError):
    pass


class UntrustedContextError(PermissionError):
    pass


@dataclass(frozen=True)
class Organization:
    org_id: str
    name: str

    def __post_init__(self) -> None:
        if not self.org_id or not self.name:
            raise ValueError("organization requires id and name")


@dataclass(frozen=True)
class Tenant:
    tenant_id: str
    org_id: str
    name: str
    status: str = "ACTIVE"

    def __post_init__(self) -> None:
        if not self.tenant_id or not self.org_id:
            raise ValueError("tenant requires id and org")
        if self.status not in {"ACTIVE", "SUSPENDED"}:
            raise ValueError("tenant status must be ACTIVE or SUSPENDED")


@dataclass(frozen=True)
class Project:
    project_id: str
    tenant_id: str
    name: str
    repo_ref: str

    def __post_init__(self) -> None:
        if not self.project_id or not self.tenant_id or not self.name:
            raise ValueError("project requires id, tenant and name")


@dataclass(frozen=True)
class WorkflowRef:
    workflow_id: str
    project_id: str


@dataclass(frozen=True)
class IdentityAssertion:
    assertion_id: str
    issuer: str
    subject: str
    org_id: str
    tenant_id: str
    project_id: str
    roles: tuple[str, ...]
    expires_at: str
    signature_verified: bool

    def __post_init__(self) -> None:
        if not all(
            (
                self.assertion_id,
                self.issuer,
                self.subject,
                self.org_id,
                self.tenant_id,
                self.project_id,
            )
        ):
            raise ValueError("identity assertion is missing a required field")
        if not self.roles:
            raise ValueError("identity assertion must carry at least one role")


@dataclass(frozen=True)
class TenantContext:
    principal_id: str
    org_id: str
    tenant_id: str
    project_id: str
    roles: tuple[str, ...]
    assertion_id: str

    @classmethod
    def from_assertion(
        cls,
        assertion: IdentityAssertion,
        *,
        trusted_issuers: frozenset[str],
        now: datetime | None = None,
    ) -> TenantContext:
        if assertion.issuer not in trusted_issuers:
            raise UntrustedContextError(f"issuer {assertion.issuer} is not trusted")
        if not assertion.signature_verified:
            raise UntrustedContextError("assertion signature is not verified")
        moment = now or datetime.now(UTC)
        if datetime.fromisoformat(assertion.expires_at) <= moment:
            raise UntrustedContextError("identity assertion has expired")
        return cls(
            principal_id=assertion.subject,
            org_id=assertion.org_id,
            tenant_id=assertion.tenant_id,
            project_id=assertion.project_id,
            roles=assertion.roles,
            assertion_id=assertion.assertion_id,
        )

    @classmethod
    def from_agent_input(cls, payload: dict) -> TenantContext:
        raise UntrustedContextError(
            "tenant context may not be constructed from agent-supplied input"
        )


def require_same_tenant(context: TenantContext, tenant_id: str) -> None:
    if context.tenant_id != tenant_id:
        raise TenantIsolationError(
            f"context tenant {context.tenant_id} cannot act on {tenant_id}"
        )


def require_role(context: TenantContext, role: str) -> None:
    if role not in context.roles:
        raise PermissionError(f"role {role} is required")


class ProjectRegistry:
    def __init__(self) -> None:
        self._orgs: dict[str, Organization] = {}
        self._tenants: dict[str, Tenant] = {}
        self._projects: dict[str, Project] = {}
        self._workflows: dict[str, WorkflowRef] = {}

    def add_org(self, org: Organization) -> None:
        if org.org_id in self._orgs:
            raise ValueError(f"organization {org.org_id} exists")
        self._orgs[org.org_id] = org

    def add_tenant(self, tenant: Tenant) -> None:
        if tenant.org_id not in self._orgs:
            raise ValueError(f"unknown organization {tenant.org_id}")
        if tenant.tenant_id in self._tenants:
            raise ValueError(f"tenant {tenant.tenant_id} exists")
        self._tenants[tenant.tenant_id] = tenant

    def add_project(self, project: Project) -> None:
        tenant = self._tenants.get(project.tenant_id)
        if tenant is None:
            raise ValueError(f"unknown tenant {project.tenant_id}")
        if tenant.status != "ACTIVE":
            raise ValueError(f"tenant {tenant.tenant_id} is suspended")
        if project.project_id in self._projects:
            raise ValueError(f"project {project.project_id} exists")
        self._projects[project.project_id] = project

    def add_workflow(self, workflow: WorkflowRef) -> None:
        if workflow.project_id not in self._projects:
            raise ValueError(f"unknown project {workflow.project_id}")
        self._workflows[workflow.workflow_id] = workflow

    def resolve(self, context: TenantContext) -> tuple[Organization, Tenant, Project]:
        org = self._orgs.get(context.org_id)
        tenant = self._tenants.get(context.tenant_id)
        project = self._projects.get(context.project_id)
        if org is None or tenant is None or project is None:
            raise TenantIsolationError("context does not resolve in the registry")
        if tenant.org_id != org.org_id:
            raise TenantIsolationError(
                "tenant does not belong to the asserted organization"
            )
        if project.tenant_id != tenant.tenant_id:
            raise TenantIsolationError("project does not belong to the asserted tenant")
        return org, tenant, project
