"""Least-privilege tool authorization (Week 5 Day 3)."""

import pytest

from adf.security.tool_guard import Role, authorize


def test_planner_can_read_but_not_execute_or_write():
    assert authorize(Role.PLANNER, "repo", "read").allowed is True
    assert authorize(Role.PLANNER, "shell", "exec").allowed is False
    assert authorize(Role.PLANNER, "repo", "write").allowed is False


def test_implementer_can_write_and_execute_tests():
    assert authorize(Role.IMPLEMENTER, "repo", "write").allowed is True
    assert authorize(Role.IMPLEMENTER, "shell", "exec").allowed is True
    assert authorize(Role.IMPLEMENTER, "test", "run").allowed is True


def test_implementer_cannot_release_or_grant_approval():
    release = authorize(Role.IMPLEMENTER, "release", "deploy")
    approval = authorize(Role.IMPLEMENTER, "approval", "grant")

    assert release.allowed is False
    assert approval.allowed is False
    assert "may not" in release.reason


def test_verifier_cannot_modify_what_it_verifies():
    assert authorize(Role.VERIFIER, "repo", "read").allowed is True
    assert authorize(Role.VERIFIER, "repo", "write").allowed is False
    assert authorize(Role.VERIFIER, "shell", "exec").allowed is False


def test_verifier_may_reconcile_but_not_submit_effects():
    assert authorize(Role.VERIFIER, "effect", "reconcile").allowed is True
    assert authorize(Role.VERIFIER, "effect", "submit").allowed is False


def test_release_identity_is_separate():
    assert authorize(Role.RELEASE, "release", "deploy").allowed is True
    assert authorize(Role.RELEASE, "shell", "exec").allowed is False


def test_unknown_tool_and_action_are_denied():
    assert authorize(Role.IMPLEMENTER, "browser", "click").allowed is False
    assert authorize(Role.IMPLEMENTER, "repo", "chmod").allowed is False


@pytest.mark.parametrize(
    "resource",
    [".env", "config/.env", "~/.ssh/id_rsa", "secrets/db.yaml", "id_ed25519"],
)
def test_secret_paths_are_denied_even_for_permitted_actions(resource):
    decision = authorize(Role.IMPLEMENTER, "repo", "read", resource=resource)

    assert decision.allowed is False
    assert "filesystem scope" in decision.reason


def test_no_agent_role_may_read_secrets():
    for role in Role:
        assert authorize(role, "secret", "read").allowed is False


def test_denied_action_is_auditable():
    event = authorize(Role.PLANNER, "shell", "exec").as_event()

    assert event["event"] == "security.tool_denied"
    assert event["role"] == "PLANNER"
    assert event["tool"] == "shell"


def test_allowed_action_produces_an_audit_event_too():
    event = authorize(Role.IMPLEMENTER, "test", "run").as_event()

    assert event["event"] == "security.tool_allowed"
