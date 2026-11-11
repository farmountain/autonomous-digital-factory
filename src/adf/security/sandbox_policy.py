"""Sandbox invariants for untrusted execution.

These are declarative expectations, checked against a description of the actual
container so a misconfigured sandbox is rejected before it runs anything.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SandboxSpec:
    read_only_root: bool = True
    network: str = "none"
    drop_all_capabilities: bool = True
    no_new_privileges: bool = True
    run_as_non_root: bool = True
    tmpfs_only_writes: bool = True

    def violations(self) -> list[str]:
        problems = []
        if not self.read_only_root:
            problems.append("root filesystem must be read-only")
        if self.network != "none":
            problems.append("network must be none for untrusted execution")
        if not self.drop_all_capabilities:
            problems.append("all capabilities must be dropped")
        if not self.no_new_privileges:
            problems.append("no-new-privileges must be set")
        if not self.run_as_non_root:
            problems.append("execution must not run as root")
        if not self.tmpfs_only_writes:
            problems.append("writes must be confined to tmpfs")
        return problems

    def assert_safe(self) -> None:
        problems = self.violations()
        if problems:
            raise ValueError("unsafe sandbox: " + "; ".join(problems))
