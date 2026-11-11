"""Rollback readiness, including what rollback cannot undo.

Reverting code does not reverse an external business effect. The plan carries
irreversible effects explicitly so a rollback report cannot imply they were
undone, and schema compatibility is checked before any migration is applied.
"""

from __future__ import annotations

from dataclasses import dataclass


class RollbackNotReady(RuntimeError):
    pass


@dataclass(frozen=True)
class Migration:
    version: str
    destructive: bool = False

    def __post_init__(self) -> None:
        if not self.version:
            raise ValueError("migration version is required.")


@dataclass(frozen=True)
class RollbackPlan:
    from_version: str
    to_version: str
    migrations: tuple[Migration, ...] = ()
    irreversible_effects: tuple[str, ...] = ()
    in_flight_workflows: int = 0

    def schema_compatible(self) -> bool:
        """Rolling back across a destructive migration is refused."""

        return not any(m.destructive for m in self.migrations)

    def readiness(self) -> dict:
        problems = []
        if not self.schema_compatible():
            problems.append("rollback crosses a destructive migration")
        if self.in_flight_workflows and not self.irreversible_effects:
            problems.append("in-flight workflows must be accounted for")
        return {
            "ready": not problems,
            "problems": problems,
            "irreversible_effects": list(self.irreversible_effects),
            "claims_effects_undone": False,
            "in_flight_workflows": self.in_flight_workflows,
        }

    def assert_ready(self) -> None:
        report = self.readiness()
        if not report["ready"]:
            raise RollbackNotReady("; ".join(report["problems"]))
