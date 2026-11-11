# Runbook: MCP secret leakage (SEV-1)

1. Detect: SecretDetected alert or `security.tool_denied` with a secret pattern.
2. Contain: revoke the credential first, then isolate the worker; do not delete logs.
3. Preserve: copy the audit chain segment and the tool events to the evidence store.
4. Assess: which tenants and workflows used the credential; list effect keys.
5. Recover: rotate the secret, re-run the affected verification, record revocation.
6. Postmortem: root cause, contributing factors, corrective action with owner.
