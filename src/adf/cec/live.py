"""Live Claude Code session driven by the CEC controller (W13-L7 extension).

The controller owns the state machine and the verdict. The Claude Code CLI is
only the executor: it receives a task prompt, works in an isolated worktree, and
its output is never trusted as acceptance. Acceptance commands are executed by
ADF, and only then does the controller decide ACCEPT / REJECT / BLOCK.
"""

from __future__ import annotations

import json
import os
import subprocess
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

from adf.cec.constitution import Decision, GateResult
from adf.cec.controller import Controller
from adf.cec.workflow import WorkflowState


class SessionError(RuntimeError):
    pass


def _git(cwd: Path, *args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def provenance(cwd: Path, client: ClaudeCodeClient) -> dict:
    """Runtime identity for an evidence record (AG-01)."""
    endpoint = os.environ.get("ANTHROPIC_BASE_URL", "")
    host = urllib.parse.urlparse(endpoint).hostname if endpoint else ""
    executable = getattr(client, "executable", "claude")
    try:
        version = subprocess.run(
            [executable, "--version"], capture_output=True, text=True, timeout=10
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        version = "unknown"
    repo_root = Path(__file__).resolve().parents[3]
    return {
        "commit": _git(repo_root, "rev-parse", "HEAD"),
        "dirty": bool(_git(repo_root, "status", "--porcelain")),
        "claude_code": version,
        "endpoint_host": host,
        "configured_model": os.environ.get("ANTHROPIC_MODEL", ""),
        "python": os.sys.version.split()[0],
    }


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    prompt: str
    acceptance_commands: tuple[str, ...]


@dataclass(frozen=True)
class SessionResult:
    session_id: str
    text: str
    cost_usd: float | None
    is_error: bool
    num_turns: int
    model: str | None = None


@dataclass
class ClaudeCodeClient:
    executable: str = "claude"
    allowed_tools: str = "Read,Write,Edit,Bash,Glob,Grep"
    permission_mode: str = "acceptEdits"
    timeout: float = 600.0
    anthropic: bool = False
    model: str | None = None
    max_budget_usd: float | None = None
    extra_env: dict[str, str] = field(default_factory=dict)

    def _environment(self) -> dict[str, str]:
        environment = dict(os.environ)
        if self.anthropic:
            for key in (
                "ANTHROPIC_BASE_URL",
                "ANTHROPIC_AUTH_TOKEN",
                "ANTHROPIC_MODEL",
                "ANTHROPIC_SMALL_FAST_MODEL",
            ):
                environment.pop(key, None)
        if self.model:
            environment["ANTHROPIC_MODEL"] = self.model
        environment.update(self.extra_env)
        return environment

    def run(self, prompt: str, cwd: Path, *, max_turns: int = 40) -> SessionResult:
        command = [
            self.executable,
            "-p",
            prompt,
            "--output-format",
            "json",
            "--max-turns",
            str(max_turns),
            "--permission-mode",
            self.permission_mode,
            "--allowedTools",
            self.allowed_tools,
        ]
        if self.model:
            command += ["--model", self.model]
        if self.max_budget_usd is not None:
            command += ["--max-budget-usd", str(self.max_budget_usd)]
        completed = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=self.timeout,
            check=False,
            env=self._environment(),
        )
        lines = [
            line
            for line in completed.stdout.strip().splitlines()
            if line.startswith("{")
        ]
        if completed.returncode != 0 or not lines:
            detail = completed.stderr[-300:]
            if lines:
                try:
                    error = json.loads(lines[-1])
                except json.JSONDecodeError:
                    error = {}
                detail = (
                    f"subtype={error.get('subtype')} "
                    f"errors={error.get('errors')} "
                    f"cost={error.get('total_cost_usd')} "
                    f"turns={error.get('num_turns')} "
                    f"result={str(error.get('result'))[:200]} "
                    f"stderr={completed.stderr[-200:]}"
                )
            raise SessionError(f"claude exited {completed.returncode}: {detail}")
        payload = json.loads(lines[-1])
        usage = payload.get("modelUsage") or {}
        return SessionResult(
            session_id=str(payload.get("session_id", "")),
            text=str(payload.get("result", "")),
            cost_usd=payload.get("total_cost_usd"),
            is_error=bool(payload.get("is_error")),
            num_turns=int(payload.get("num_turns", 0)),
            model=next(iter(usage), None),
        )


def _run_acceptance(
    command: str, cwd: Path, timeout: float = 300.0
) -> tuple[bool, str]:
    completed = subprocess.run(
        command,
        shell=True,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    detail = (completed.stdout + completed.stderr).strip().splitlines()
    return completed.returncode == 0, (detail[-1] if detail else "")


@dataclass
class LiveExecution:
    spec: TaskSpec
    cwd: Path
    client: ClaudeCodeClient
    controller: Controller = field(default_factory=Controller)
    session: SessionResult | None = None
    gates: list[dict] = field(default_factory=list)
    decision: Decision | None = None
    route: str | None = None

    def run(self, *, max_turns: int = 40) -> dict:
        if not self.spec.acceptance_commands:
            raise ValueError("a task without acceptance commands cannot be executed")
        for state in (
            WorkflowState.SPECIFIED,
            WorkflowState.IMPACT_ANALYZED,
            WorkflowState.PLANNED,
            WorkflowState.TEST_DEFINED,
            WorkflowState.IMPLEMENTING,
        ):
            self.controller.request(state)

        self.session = self.client.run(self.spec.prompt, self.cwd, max_turns=max_turns)
        if self.session.is_error:
            raise SessionError(f"session {self.session.session_id} reported an error")

        self.controller.request(WorkflowState.TESTING)
        gate_results: list[GateResult] = []
        for command in self.spec.acceptance_commands:
            passed, detail = _run_acceptance(command, self.cwd)
            self.gates.append({"command": command, "passed": passed, "detail": detail})
            gate_results.append(GateResult(name=command, passed=passed))

        self.decision, self.route = self.controller.evaluate(
            tuple(gate_results), spec_present=True, complexity_delta=0
        )
        if self.decision is Decision.ACCEPT:
            self.controller.request(WorkflowState.VERIFIED)

        return {
            "task_id": self.spec.task_id,
            "cwd": str(self.cwd),
            "provenance": provenance(self.cwd, self.client),
            "session": {
                "session_id": self.session.session_id,
                "num_turns": self.session.num_turns,
                "cost_usd": self.session.cost_usd,
                "model": self.session.model,
                "text": self.session.text,
            },
            "gates": self.gates,
            "decision": self.decision.value,
            "route": self.route,
            "workflow_state": self.controller.workflow.state.value,
            "events": self.controller.events,
        }
