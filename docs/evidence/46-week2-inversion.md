# Week 2 inversion checklist — closing the last PARTIAL

Date: 2026-11-11
Raw log: `docs/evidence/46-week2-inversion.txt`

## What was missing

Risks answered "what might go wrong"; nothing answered, per requirement, "if this
requirement were misread, omitted, violated or falsely declared complete, how
would we detect it?" That is the inversion question, and no validator enforced it.

## Implementation

`src/adf/planning/inversion.py`

    FailureModeCheck: id, requirement_id, failure_scenario, consequence,
                      detection_method, prevention_or_mitigation,
                      verification_criterion, severity
    validate_failure_modes(checks, requirement_ids, security_requirement_ids)

Enforced invariants:

1. Every requirement has at least one check (completeness).
2. No unknown requirement ids.
3. No duplicate check ids.
4. failure_scenario, detection_method and verification_criterion are non-empty.
5. HIGH and CRITICAL require an explicit mitigation.
6. Security requirements must be covered; checked before general completeness so
   the error names the security gap.

Severity is authored, never manufactured: the validator has no rule that forces a
CRITICAL scenario.

## Fixture

`examples/expense_management/failure_modes.yaml`: 10 checks over 9 requirements,
including the three security requirements (REQ-003 self-approval, REQ-004
cross-user read, REQ-005 audit tampering).

## Verification

    all requirements covered                 PASS
    omitted requirement                      InversionError: Requirements without a failure-mode check
    unknown requirement id                   InversionError: unknown requirement
    empty detection method                   InversionError: empty detection_method
    HIGH without mitigation                  InversionError: without a mitigation
    security scenario removed                InversionError: Security requirements without
    duplicate id                             InversionError: Duplicate failure-mode id
    serialize round trip                     PASS

Capstone: 10 checks, 9 requirements, security REQ-003/004/005 covered, artifact
section `failure_modes` + `inversion`, plan digest refreshed.

## Gate

308 tests, 100% statement (636) and branch (162) coverage, Ruff clean,
container suite green, CI green.
