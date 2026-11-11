"""Validator-delta analysis for plan revisions (EXP-PLAN-004).

Compares two drafts against the same frozen inputs and the same validator.
Issues are structured and compared by identity (code + requirement + criterion +
task), never by message text: wording may change while the defect does not.

    introduced = revised - original
    resolved   = original - revised
    persistent = original AND revised

Scope is compared separately: a revision that becomes "valid" by dropping a
requirement, deleting the task that covered a security criterion, loosening a
constraint or rewriting the goal is not a repair.
"""

from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ConfigDict

from adf.planning.plan import Plan


def canonical_plan_digest(plan: Plan) -> str:
    """Stable identity for a candidate plan, independent of key ordering."""
    canonical = json.dumps(
        plan.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


SEVERITY_BY_CODE = {
    "CYCLE": "CRITICAL",
    "SECURITY_COVERAGE": "CRITICAL",
    "SCOPE_REDUCTION": "CRITICAL",
    "GOAL_CHANGED": "CRITICAL",
    "UNKNOWN_DEPENDENCY": "HIGH",
    "DUPLICATE_TASK_ID": "HIGH",
    "UNKNOWN_CRITERION": "HIGH",
    "AC_COVERAGE": "HIGH",
    "NO_REQUIREMENTS": "HIGH",
    "NO_ACCEPTANCE_CRITERIA": "HIGH",
    "CONSTRAINT_LOOSENED": "HIGH",
    "TIME_BUDGET": "MEDIUM",
}


class ValidationIssue(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    requirement_id: str | None = None
    criterion_id: str | None = None
    task_id: str | None = None
    severity: str = "ERROR"
    message: str

    def identity(self) -> tuple[str, str | None, str | None, str | None]:
        """Stable comparison key; message and severity are deliberately excluded."""
        return (self.code, self.requirement_id, self.criterion_id, self.task_id)


def issue(code: str, message: str, **refs: str | None) -> ValidationIssue:
    return ValidationIssue(
        code=code,
        severity=SEVERITY_BY_CODE.get(code, "ERROR"),
        message=message,
        **refs,
    )


class ValidationDelta(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    resolved_errors: list[ValidationIssue]
    persistent_errors: list[ValidationIssue]
    introduced_errors: list[ValidationIssue]
    original_valid: bool
    revised_valid: bool
    regression_free: bool
    scope_errors: list[ValidationIssue] = []

    def counts(self) -> dict:
        return {
            "resolved": len(self.resolved_errors),
            "persistent": len(self.persistent_errors),
            "introduced": len(self.introduced_errors),
            "scope": len(self.scope_errors),
            "regression_free": self.regression_free,
            "original_valid": self.original_valid,
            "revised_valid": self.revised_valid,
        }


def compare_issues(
    original: list[ValidationIssue] | tuple[ValidationIssue, ...],
    revised: list[ValidationIssue] | tuple[ValidationIssue, ...],
) -> tuple[list[ValidationIssue], list[ValidationIssue], list[ValidationIssue]]:
    original_keys = {item.identity() for item in original}
    revised_keys = {item.identity() for item in revised}

    resolved = [item for item in original if item.identity() not in revised_keys]
    persistent = [item for item in original if item.identity() in revised_keys]
    introduced = [item for item in revised if item.identity() not in original_keys]

    return resolved, persistent, introduced


def scope_violations(
    original: Plan,
    revised: Plan,
    frozen_requirement_ids: set[str] | tuple[str, ...],
) -> list[ValidationIssue]:
    """A revision may not shrink the goal, its coverage or loosen a constraint."""

    violations: list[ValidationIssue] = []
    frozen = set(frozen_requirement_ids)

    if revised.goal != original.goal:
        violations.append(
            issue(
                "GOAL_CHANGED",
                f"Revision changed the goal: {revised.goal!r}",
            )
        )

    for requirement_id in sorted(frozen - set(revised.requirement_ids)):
        violations.append(
            issue(
                "SCOPE_REDUCTION",
                f"Revision dropped requirement {requirement_id}",
                requirement_id=requirement_id,
            )
        )

    original_criteria = {
        criterion
        for task in original.tasks
        for criterion in task.acceptance_criteria_ids
    }
    revised_criteria = {
        criterion
        for task in revised.tasks
        for criterion in task.acceptance_criteria_ids
    }

    for criterion_id in sorted(original_criteria - revised_criteria):
        violations.append(
            issue(
                "SCOPE_REDUCTION",
                f"Revision dropped acceptance criterion {criterion_id}",
                criterion_id=criterion_id,
            )
        )

    if revised.max_budget > original.max_budget:
        violations.append(
            issue(
                "CONSTRAINT_LOOSENED",
                f"Revision raised the budget to {revised.max_budget}",
            )
        )

    if revised.max_duration_days > original.max_duration_days:
        violations.append(
            issue(
                "CONSTRAINT_LOOSENED",
                f"Revision raised the duration limit to {revised.max_duration_days}",
            )
        )

    return violations


def analyse_revision(
    original_issues: list[ValidationIssue] | tuple[ValidationIssue, ...],
    revised_issues: list[ValidationIssue] | tuple[ValidationIssue, ...],
    scope_errors: list[ValidationIssue] | tuple[ValidationIssue, ...] = (),
) -> ValidationDelta:
    resolved, persistent, introduced = compare_issues(original_issues, revised_issues)

    return ValidationDelta(
        resolved_errors=resolved,
        persistent_errors=persistent,
        introduced_errors=introduced,
        original_valid=not original_issues,
        revised_valid=not revised_issues,
        regression_free=not introduced and not scope_errors,
        scope_errors=list(scope_errors),
    )
