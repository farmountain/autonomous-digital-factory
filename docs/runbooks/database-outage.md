# Runbook: database outage (SEV-2)

1. Detect: readiness false with postgres UNAVAILABLE, or ledger write failures.
2. Contain: stop new executions; let authorised in-flight work reach a checkpoint.
3. Preserve: do not fabricate state; checkpoint is not the business ledger.
4. Assess: which runs have OUTCOME_UNKNOWN effects from before the outage.
5. Recover: restore, then reconcile unknown outcomes before any retry.
6. Postmortem: outage window, affected runs, reconciliation results.
