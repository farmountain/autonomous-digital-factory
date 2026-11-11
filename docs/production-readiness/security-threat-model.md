# Security threat model

STRIDE model with eight threats across intent, execution, evidence and release;
every entry carries a control and a test reference, and a missing category makes
the model fail validation.

Controls: default-deny tool matrix (planner cannot execute, verifier cannot write,
implementer cannot release or approve), https-only egress with metadata endpoints
blocked, secret scanning that never echoes the value, sandbox invariants, and a
policy engine that denies on tenant mismatch, unknown environment or unavailable
policy source.

Evidence: config/security/threat_model.yaml, docs/evidence/61-week5-day3-security.md,
tests/test_prompt_injection.py, tests/test_tool_authorization.py.
