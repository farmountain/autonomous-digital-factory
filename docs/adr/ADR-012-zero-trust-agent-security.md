# ADF-ADR-012: Zero-Trust Agent Security

## Status
Accepted (Week 5)

## Context
A model, repository or tool response may be adversarial; the Week 3 guard is execution-level only.

## Decision
Default-deny tool matrix per role; egress allowlist; secret scanning; sandbox invariants; principals bound to tenant/action/environment with fail-closed policy.

## Alternatives
Trust the model's stated intent; role names without authenticated principals.

## Consequences
Production identity remains NOT TESTED; the matrix is code, not configurable by agents.

## Security impact
Planner cannot execute, verifier cannot write, implementer cannot release; denied actions are auditable.

## Tests
tests/test_tool_authorization.py; tests/test_prompt_injection.py; tests/test_network_egress.py
