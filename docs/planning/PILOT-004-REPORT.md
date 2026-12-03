# PILOT-004 — root-cause report and v3 evidence

Date: 2026-12-03
Artifact: `eea77e9` on `pilot/PILOT-004e`
Pull request: https://github.com/farmountain/autonomous-digital-factory/pull/2

## Result

PILOT-004 passed all pilot gates.

- test write -> failing pytest (exit 2, recorded) -> source write
- agent cost $0.207; independent review (claude-sonnet-4-5) $0.290, ACCEPT
- scope ok, artifact committed, evidence verify all true
- files: `src/adf/ops/backoff.py`, `tests/plan/test_pilot_backoff.py`

## ReAct chain and root causes

Attempt 1 (cap $0.50) exited with an opaque `claude exited 1`; only the
`unrecognized_model` warning was surfaced. Fix: parse the CLI's JSON error and
report subtype, errors, cost and turns.

Attempt 2 (cap $0.55) showed `error_max_budget_usd` after 37 turns. The agent
had written the test and run pytest, but the TDD gate still denied the source
write. Root cause: the logger parsed only `EXIT_CODE=N`; Claude reports failed
Bash calls as `Exit code N` in stdout. Fix: parse both forms and a structured
`exitCode` (`8920212`).

Attempt 3 (cap $0.35) still denied the source write. Transcript showed pytest
ran and failed, but no event was recorded. Root cause: Claude's `PostToolUse`
hook does not fire for failed Bash calls; failures use `PostToolUseFailure`,
whose payload carries `error: "Exit code N"` and no `tool_response`. Fix: add
the `PostToolUseFailure` hook and parse its `error` field (`1843d22`).

Attempt 4 passed TDD (red exit 2) but the review session hit its $0.15 cap
(cost $0.304). Fix: review cap raised to $0.35. Attempt 4 is retained as
`PILOT-004-attempt1.json`.

Attempt 5 passed: agent $0.207, review $0.290.

## Cost disclosure

Approved budget: $0.70. Actual across the diagnosis runs is about $2.4
(agent + review for five attempts plus probes), because each root cause required
a new live session. The approved cap was per-run, not cumulative; the overrun is
recorded here rather than hidden.

## Residual

- The review is still a model (sonnet), not a human. PR #2 is the human gate.
- Artifact evidence is hash-bound to the artifact commit, not signed.
- The pilot runner does not retry a transport failure automatically; each
  attempt is a separate branch/worktree.
