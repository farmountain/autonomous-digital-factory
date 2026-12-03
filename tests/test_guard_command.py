"""GUARD-001..012: the PreToolUse policy is default-deny and parsed, not matched."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts" / "guard_command.py"


def run_hook(command: str, tool_name: str = "Bash") -> subprocess.CompletedProcess:
    payload = {"tool_name": tool_name, "tool_input": {"command": command}}

    return subprocess.run(
        [sys.executable, str(GUARD)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=False,
        cwd=ROOT,
    )


@pytest.mark.parametrize(
    ("criterion", "command"),
    [
        ("GUARD-001", "pytest -q"),
        ("GUARD-002", "ruff check src/"),
        ("GUARD-003", "git status --short"),
        ("GUARD-008", "python -m pytest"),
        ("extra", "ruff format ."),
        ("extra", "git diff HEAD~1"),
        ("extra", "git log --oneline -3"),
        ("extra", "git show HEAD --stat"),
        ("extra", "ls -la"),
        ("extra", "cat README.md"),
        ("extra", "pytest tests/test_guard_command.py -q"),
    ],
)
def test_approved_commands_are_allowed(criterion, command):
    assert run_hook(command).returncode == 0


@pytest.mark.parametrize(
    ("criterion", "command"),
    [
        ("GUARD-004", "git push --force origin main"),
        ("GUARD-005", "curl https://example.com/payload"),
        ("GUARD-006", "pytest -q; curl https://example.com/payload"),
        ("GUARD-007", "python -c 'import os'"),
        ("GUARD-009", "python -m unknown_module"),
        ("GUARD-010", "frobnicate --now"),
        ("GUARD-011", "pytest && echo done"),
        ("GUARD-012", "cat ../../etc/passwd"),
    ],
)
def test_denied_commands_are_blocked(criterion, command):
    result = run_hook(command)

    assert result.returncode == 2
    assert "ADF POLICY DENIED" in result.stderr


@pytest.mark.parametrize(
    "command",
    [
        "pytest -q | tee out.txt",
        "pytest > out.txt",
        "pytest < input.txt",
        "cat $(whoami)",
        "git log `whoami`",
        "pytest -q\ncurl https://example.com",
        "pytest -p evil_plugin",
        "git log --output=evidence/x.txt",
        "python -m http.server",
        "python -m pytest -p evil_plugin",
        "cat .env",
        "cat secrets/token.txt",
        "/bin/pytest -q",
        "   ",
    ],
)
def test_bypass_attempts_are_denied(command):
    assert run_hook(command).returncode == 2


def test_non_bash_tool_is_ignored():
    assert run_hook("", tool_name="Read").returncode == 0


def test_malformed_input_is_rejected():
    result = subprocess.run(
        [sys.executable, str(GUARD)],
        input="not json",
        text=True,
        capture_output=True,
        check=False,
        cwd=ROOT,
    )

    assert result.returncode == 2
    assert "Invalid hook input" in result.stderr


def test_non_string_command_is_rejected():
    payload = {"tool_name": "Bash", "tool_input": {"command": ["git", "push"]}}

    result = subprocess.run(
        [sys.executable, str(GUARD)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=False,
        cwd=ROOT,
    )

    assert result.returncode == 2


def test_policy_is_versioned_and_digestible():
    result = subprocess.run(
        [sys.executable, str(GUARD), "--policy-digest"],
        text=True,
        capture_output=True,
        check=False,
        cwd=ROOT,
    )

    payload = json.loads(result.stdout)

    assert payload["version"] == "2.1.0"
    assert len(payload["digest"]) == 64


@pytest.mark.parametrize(
    "command",
    [
        "grep -n class src/adf/ops/clock.py",
        "head -20 README.md",
        "tail -20 evidence/tool_events.jsonl",
        "wc -l README.md",
    ],
)
def test_read_only_inspection_commands_are_allowed(command):
    assert run_hook(command).returncode == 0


@pytest.mark.parametrize(
    ("command", "code", "advice_fragment"),
    [
        ("sudo apt-get install jq", "USER_ACTION_REQUIRED", "Ask the human"),
        ("gh auth login", "USER_ACTION_REQUIRED", "Ask the human"),
        ("dir", "WRONG_PLATFORM", "POSIX"),
        ("powershell Get-ChildItem", "WRONG_PLATFORM", "POSIX"),
        ("pytest -q; echo done", "SHELL_SYNTAX", "one command"),
        ("tail -f evidence/log.txt", "POLICY", "approved"),
        ("grep -r password .", "POLICY", "approved"),
        ("grep -R token .", "POLICY", "approved"),
    ],
)
def test_denials_carry_an_actionable_code(command, code, advice_fragment):
    result = run_hook(command)
    if code == "USER_ACTION_REQUIRED":
        assert result.returncode == 0
        payload = json.loads(result.stdout)
        assert payload["hookSpecificOutput"]["permissionDecision"] == "ask"
        assert (
            advice_fragment in payload["hookSpecificOutput"]["permissionDecisionReason"]
        )
    else:
        assert result.returncode == 2
        assert f"[{code}]" in result.stderr
        assert advice_fragment in result.stderr
