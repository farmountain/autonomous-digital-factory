# Runbook: infinite agent loop (SEV-2)

1. Detect: repeated replanning attempts or budget exhaustion.
2. Contain: cancel the run (CancellationToken) and block new work on the scope.
3. Preserve: attempt records, plan digests, budget ledger rows.
4. Assess: whether any external effect was submitted before the stop.
5. Recover: escalate to a human; do not raise the iteration cap silently.
6. Postmortem: what made the planner loop and which guard should have caught it.
