"""W7-D1 — tenant/project hierarchy and trusted tenant context."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from adf.tenants import (
    IdentityAssertion,
    Organization,
    Project,
    ProjectRegistry,
    Tenant,
    TenantContext,
    TenantIsolationError,
    UntrustedContextError,
    WorkflowRef,
    require_role,
    require_same_tenant,
)

TRUSTED = frozenset({"https://idp.example"})
NOW = datetime(2026, 6, 1, tzinfo=UTC)


def assertion(**overrides: object) -> IdentityAssertion:
    base: dict[str, object] = dict(
        assertion_id="a1",
        issuer="https://idp.example",
        subject="agent-1",
        org_id="org-1",
        tenant_id="tenant-a",
        project_id="proj-1",
        roles=("planner",),
        expires_at="2026-06-01T01:00:00+00:00",
        signature_verified=True,
    )
    base.update(overrides)
    return IdentityAssertion(**base)  # type: ignore[arg-type]


def registry() -> ProjectRegistry:
    reg = ProjectRegistry()
    reg.add_org(Organization("org-1", "Acme"))
    reg.add_tenant(Tenant("tenant-a", "org-1", "Team A"))
    reg.add_project(Project("proj-1", "tenant-a", "Factory", "git@example/repo"))
    reg.add_workflow(WorkflowRef("wf-1", "proj-1"))
    return reg


def test_context_resolves_the_registry_hierarchy():
    context = TenantContext.from_assertion(
        assertion(), trusted_issuers=TRUSTED, now=NOW
    )
    org, tenant, project = registry().resolve(context)
    assert (org.org_id, tenant.tenant_id, project.project_id) == (
        "org-1",
        "tenant-a",
        "proj-1",
    )
    assert context.roles == ("planner",)
    require_role(context, "planner")


def test_same_tenant_access_is_allowed():
    context = TenantContext.from_assertion(
        assertion(), trusted_issuers=TRUSTED, now=NOW
    )
    require_same_tenant(context, "tenant-a")


def test_negative_cross_tenant_access_is_denied():
    context = TenantContext.from_assertion(
        assertion(), trusted_issuers=TRUSTED, now=NOW
    )
    with pytest.raises(TenantIsolationError, match="cannot act on"):
        require_same_tenant(context, "tenant-b")


def test_negative_untrusted_issuer_or_unverified_signature_is_rejected():
    with pytest.raises(UntrustedContextError, match="not trusted"):
        TenantContext.from_assertion(
            assertion(issuer="https://evil.example"), trusted_issuers=TRUSTED, now=NOW
        )
    with pytest.raises(UntrustedContextError, match="signature"):
        TenantContext.from_assertion(
            assertion(signature_verified=False), trusted_issuers=TRUSTED, now=NOW
        )


def test_negative_expired_assertion_is_rejected():
    with pytest.raises(UntrustedContextError, match="expired"):
        TenantContext.from_assertion(
            assertion(expires_at="2026-05-31T00:00:00+00:00"),
            trusted_issuers=TRUSTED,
            now=NOW,
        )


def test_negative_agent_supplied_tenant_context_is_rejected():
    with pytest.raises(UntrustedContextError, match="agent-supplied"):
        TenantContext.from_agent_input(
            {"tenant_id": "tenant-a", "project_id": "proj-1"}
        )


def test_negative_project_from_another_tenant_does_not_resolve():
    reg = registry()
    context = TenantContext.from_assertion(
        assertion(), trusted_issuers=TRUSTED, now=NOW
    )
    reg.add_org(Organization("org-2", "Other"))
    reg.add_tenant(Tenant("tenant-b", "org-2", "Team B"))
    reg.add_project(Project("proj-2", "tenant-b", "Other", "git@example/b"))
    forged = TenantContext(
        principal_id=context.principal_id,
        org_id="org-1",
        tenant_id="tenant-b",
        project_id="proj-2",
        roles=context.roles,
        assertion_id=context.assertion_id,
    )
    with pytest.raises(TenantIsolationError, match="organization"):
        reg.resolve(forged)


def test_negative_suspended_tenant_cannot_accept_projects():
    reg = ProjectRegistry()
    reg.add_org(Organization("org-1", "Acme"))
    reg.add_tenant(Tenant("tenant-a", "org-1", "Team A", status="SUSPENDED"))
    with pytest.raises(ValueError, match="suspended"):
        reg.add_project(Project("p", "tenant-a", "P", "git@example/p"))
