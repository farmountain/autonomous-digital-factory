# Evidence Rules

## Required fields

Every evidence record carries: `evidence_id`, `task_id`, `criterion_id`,
`evidence_type`, `command`, `exit_code`, `timestamp`, `artifact_ref`, `digest`
and `verifier`.

## Rules

- Evidence is produced by executing a command, never by asserting an outcome.
- The exit code recorded is the process exit code, including timeouts (124).
- The digest is the SHA-256 of the evidence file as written.
- Evidence output is redacted for values whose variable names look secret.
- A FAILED record is kept; deleting a red run is falsification.
- Evidence never stores raw secrets, tokens or personal data.

## Retention

Commit only schema, sample and baseline evidence. Run logs belong in the
ADF run store, not in Git.
