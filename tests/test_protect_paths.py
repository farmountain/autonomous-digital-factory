"""Tests for the protected-path hook (gate-runner tamper defence)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "protect_paths.py"
spec = importlib.util.spec_from_file_location("protect_paths", MODULE_PATH)
protect = importlib.util.module_from_spec(spec)
spec.loader.exec_module(protect)

ROOT = Path("/repo")


def test_source_changes_are_allowed():
    assert protect.decide("src/adf/business/approval.py", ROOT) == (True, "allowed")
    assert protect.decide("tests/plan/test_new.py", ROOT) == (True, "allowed")


def test_gate_runner_and_plan_are_protected():
    allowed, reason = protect.decide("scripts/adf_plan_gate_runner.py", ROOT)
    assert allowed is False and "protected file" in reason
    assert protect.decide("docs/planning/adf-12-week-plan.yaml", ROOT)[0] is False
    assert protect.decide("scripts/guard_command.py", ROOT)[0] is False


def test_hooks_settings_and_evidence_are_protected():
    assert protect.decide(".claude/settings.json", ROOT)[0] is False
    assert protect.decide(".github/workflows/ci.yml", ROOT)[0] is False
    assert protect.decide("evidence/plan/status.json", ROOT)[0] is False
    assert protect.decide("docs/evidence/11-manifest.sha256", ROOT)[0] is False


def test_absolute_and_escaping_paths_are_denied():
    assert protect.decide("/etc/passwd", ROOT)[0] is False
    assert protect.decide("../outside.py", ROOT)[0] is False
    assert protect.decide("src/../../escape.py", ROOT)[0] is False


def test_absolute_path_inside_repo_is_evaluated_as_relative():
    allowed, reason = protect.decide("/repo/src/adf/cec/hooks.py", ROOT)
    assert allowed is True
    assert protect.decide("/repo/.claude/settings.json", ROOT)[0] is False
