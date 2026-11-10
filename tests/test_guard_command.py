import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts" / "guard_command.py"


def run_hook(tool_name: str, command: str) -> subprocess.CompletedProcess:
    payload = {"tool_name": tool_name, "tool_input": {"command": command}}

    return subprocess.run(
        [sys.executable, str(GUARD)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=False,
    )


def test_normal_pytest_is_allowed():
    assert run_hook("Bash", "pytest -q").returncode == 0


def test_ruff_is_allowed():
    assert run_hook("Bash", "ruff check .").returncode == 0


def test_force_push_is_blocked():
    assert run_hook("Bash", "git push origin main --force").returncode == 2


def test_short_force_push_is_blocked():
    assert run_hook("Bash", "git push -f origin main").returncode == 2


def test_kubernetes_delete_is_blocked():
    assert run_hook("Bash", "kubectl delete deployment api").returncode == 2


def test_docker_push_is_blocked():
    assert run_hook("Bash", "docker push registry/adf:latest").returncode == 2


def test_non_bash_tool_is_ignored():
    assert run_hook("Read", "").returncode == 0


def test_malformed_input_is_rejected():
    result = subprocess.run(
        [sys.executable, str(GUARD)],
        input="not json",
        text=True,
        capture_output=True,
        check=False,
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
    )

    assert result.returncode == 2


def test_denial_message_is_explicit():
    result = run_hook("Bash", "terraform apply -auto-approve")

    assert "ADF POLICY DENIED" in result.stderr
