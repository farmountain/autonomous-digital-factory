# Runbook: deployment failure (SEV-2/3)

1. Detect: canary HALT verdict or failed release gate.
2. Contain: stop promotion; keep the previous artifact digest live.
3. Preserve: release decision event, gate evidence references, canary stage results.
4. Rollback: run `RollbackPlan.assert_ready()`; confirm no destructive migration.
5. Assess: in-flight workflows and irreversible external effects are listed, not undone.
6. Recover: verify the previous version's health and re-run smoke tests.
