# ADF-ADR-016: Controlled Deployment and Rollback

## Status
Accepted (Week 5)

## Context
A release must be authorized, integrity-checked and reversible.

## Decision
Release gate Q/S/T/E/A/R with evidence-bound components; artifact digest identity; canary with sample minimums; rollback plan that refuses destructive migrations and never claims external effects undone.

## Alternatives
Branch-based releases; approval by name only.

## Consequences
Deployment, canary and rollback are policy checks here, not executed operations.

## Security impact
Release identity is a service identity; an agent identity is denied.

## Tests
tests/test_release.py
