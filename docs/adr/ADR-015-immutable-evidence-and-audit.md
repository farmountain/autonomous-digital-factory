# ADF-ADR-015: Immutable Evidence and Audit

## Status
Accepted (Week 5)

## Context
Accepted outcomes need a traceable history that reveals tampering.

## Decision
Append-only hash chain over JSONL with index and prev-hash, resuming after restart; provenance chain from goal to production outcome; coverage report.

## Alternatives
Mutable logs; hashing without stating its limits.

## Consequences
Hashing is not proof of truth; external anchors are NOT IMPLEMENTED.

## Security impact
Deletion, reordering and payload edits are detected; a rewritten chain is not.

## Tests
tests/test_audit_chain.py
