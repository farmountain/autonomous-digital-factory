# Runbook — failure recovery

## Classify first

Use `adf.harness.recovery.classify_failure` on the error message. Never retry a
SECURITY, AUTHORIZATION or RESOURCE failure automatically.

| Category | Automatic action |
|---|---|
| TRANSIENT | retry within `RetryPolicy.max_attempts` |
| CODE_DEFECT | analyse, fix, re-verify |
| SPECIFICATION | replan (REPLANNING state) |
| ENVIRONMENT | repair the environment or stop |
| AUTHORIZATION | escalate to a human |
| SECURITY | stop the task; do not proceed |
| RESOURCE | stop and re-budget |

## Record the failure

Every failure records: execution id, task id, category, message, last successful
step, git commit, changed files, retry count and recovery action
(`adf.harness.recovery.record_failure`).

## Recovery is verified, not declared

Recovery succeeds only when the original acceptance tests pass again and fresh
evidence is stored. "The agent says it is fixed" is not a recovery.
