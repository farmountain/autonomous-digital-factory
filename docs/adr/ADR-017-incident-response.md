# ADF-ADR-017: Incident Response

## Status
Accepted (Week 5)

## Context
Failures need a defined severity, containment and learning loop.

## Decision
Severity mapping with unknown signals defaulting to SEV-3; containment requiring authorization and forbidding evidence destruction; postmortems with required fields; three committed exercises.

## Alternatives
Ad-hoc response; containment that deletes logs.

## Consequences
Exercises are scripted, not live drills; no paging integration.

## Security impact
Revocations are recorded; forensic evidence is preserved.

## Tests
tests/test_incident.py; evidence/week5/incidents
