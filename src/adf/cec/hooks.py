"""Deterministic Claude Code hook policy (W13-L5).

Hooks are a control surface, not an OS sandbox: they block missing task context,
out-of-scope files, file-count overruns and a stop with unverified work. The
policy is a pure function so it can be tested without a live agent.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HookPolicy:
    active_task: str
    allowed_files: tuple[str, ...]
    changed_files: tuple[str, ...]
    tests_run: bool
    evidence_valid: bool
    security_passed: bool
    max_files: int = 5

    def __post_init__(self) -> None:
        if self.max_files < 1:
            raise ValueError("max_files must be positive")


def pre_tool_use(policy: HookPolicy, tool: str, path: str = "") -> tuple[bool, str]:
    if tool in {"write", "edit"}:
        if not policy.active_task:
            return False, "no active task"
        if path and path not in policy.allowed_files:
            return False, f"file not allowed: {path}"
        if len(set(policy.changed_files) | {path}) > policy.max_files:
            return False, "changed file budget exceeded"
    return True, ""


def post_tool_use(policy: HookPolicy, tool: str, path: str = "") -> dict:
    return {
        "event": "tool_use",
        "task": policy.active_task,
        "tool": tool,
        "path": path,
        "changed_files": list(policy.changed_files),
    }


def stop_gate(policy: HookPolicy) -> tuple[bool, tuple[str, ...]]:
    reasons: list[str] = []
    if not policy.active_task:
        reasons.append("task is not approved")
    if not policy.tests_run:
        reasons.append("tests were not run")
    if not policy.evidence_valid:
        reasons.append("evidence is missing or stale")
    if not policy.security_passed:
        reasons.append("security gate failed")
    return (not reasons, tuple(reasons))
