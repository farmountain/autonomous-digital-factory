"""Inversion: how could each requirement fail, and how would we know?

Week 2 section 9. A risk register says what might go wrong; an inversion
checklist says, per requirement, how a misunderstanding, omission, violation or
false completion claim would be *detected*. The validator enforces completeness
and evidence quality — it does not manufacture severity.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

SEVERITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
MITIGATION_REQUIRED = frozenset({"HIGH", "CRITICAL"})


class Severity(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class FailureModeCheck(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    requirement_id: str
    failure_scenario: str
    consequence: str
    detection_method: str
    prevention_or_mitigation: str = ""
    verification_criterion: str
    severity: Severity


class InversionError(Exception):
    """Raised when the checklist cannot support a plan."""


def validate_failure_modes(
    checks: tuple[FailureModeCheck, ...] | list[FailureModeCheck],
    requirement_ids: set[str] | tuple[str, ...],
    security_requirement_ids: set[str] | tuple[str, ...] = (),
) -> None:
    """Raise unless every requirement has a well-evidenced failure check."""

    requirements = set(requirement_ids)
    security = set(security_requirement_ids)
    seen: set[str] = set()
    covered: set[str] = set()

    for check in checks:
        if check.id in seen:
            raise InversionError(f"Duplicate failure-mode id: {check.id}")

        seen.add(check.id)

        if check.requirement_id not in requirements:
            raise InversionError(
                f"Failure mode {check.id} references unknown requirement "
                f"{check.requirement_id}"
            )

        for field in ("failure_scenario", "detection_method", "verification_criterion"):
            if not getattr(check, field).strip():
                raise InversionError(f"Failure mode {check.id} has an empty {field}")

        if (
            check.severity in MITIGATION_REQUIRED
            and not check.prevention_or_mitigation.strip()
        ):
            raise InversionError(
                f"Failure mode {check.id} is {check.severity} without a mitigation"
            )

        covered.add(check.requirement_id)

    uncovered_security = security - covered

    if uncovered_security:
        raise InversionError(
            "Security requirements without a failure-mode check: "
            f"{sorted(uncovered_security)}"
        )

    missing = requirements - covered

    if missing:
        raise InversionError(
            f"Requirements without a failure-mode check: {sorted(missing)}"
        )
