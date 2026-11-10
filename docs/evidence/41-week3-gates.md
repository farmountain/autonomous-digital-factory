# Week 3 — Claude Code Engineering Harness: gates G1–G10

Date: 2026-11-10
Suite: 251 tests, 100% statement/branch coverage, ruff clean
Sandbox: `docker compose run --rm adf-verifier` -> 251 passed, exit 0

## Gate table

| Gate | Requirement | Result | Evidence |
|---|---|---|---|
| G1 | `CLAUDE.md` and Rules load | PARTIAL | 5 rules present (`.claude/rules/*.md`), `tests/test_harness_config.py::test_five_rules_exist`; `CLAUDE.md` still the Week 1 version — the Week 3 expansion is staged at `docs/evidence/CLAUDE-md-proposed-week3.md` because writes to protected agent-instruction files need explicit approval (the prompt timed out). Core rules asserted by `::test_claude_md_carries_the_core_rules` |
| G2 | 4 skills callable | PASS | `.claude/skills/{tdd,implement-task,code-review,verify-release}/SKILL.md`, frontmatter validated by `::test_four_skills_have_trigger_frontmatter` |
| G3 | 4 subagents with defined duties | PASS | `.claude/agents/{architect,implementer,test-engineer,security-reviewer}.md`, `::test_four_agents_exist_with_names` |
| G4 | Disallowed operations actually restricted | PASS | `.claude/settings.json` deny list (`.env`, `secrets/**`, production paths) + `scripts/guard_command.py`; `tests/test_guard_command.py` (10 cases: force-push, kubectl delete, docker push blocked; pytest/ruff allowed) |
| G5 | Dangerous operations blocked by hooks | PASS (policy level) | `PreToolUse` Bash hook wired to `guard_command.py` in settings; `::test_settings_deny_dangerous_paths_and_wire_the_guard`. The hook is exercised as a subprocess, not through a live Claude Code session |
| G6 | Verification environment has least privilege | PASS | `compose.yaml`: `read_only: true`, `tmpfs /tmp`, `cap_drop: ALL`, `no-new-privileges`, `network_mode: none`; image built and `pytest` ran inside it (251 passed) |
| G7 | Real exit codes, logs and hashes saved | PASS | `adf.harness.evidence`: `execute_verification` (no shell, allowlist, timeout 124, redaction, SHA-256 digest); `tests/test_harness_evidence.py` (11 cases); capstone records in `evidence/ADF-W3-001/` |
| G8 | Illegal state transitions rejected | PASS | `adf.harness.execution` 9-state machine; `tests/test_execution.py` (12 cases: EXECUTING→ACCEPTED rejected, ACCEPTED terminal, evidence required) |
| G9 | Retries bounded and failures classified | PASS | `adf.harness.recovery`; `tests/test_recovery.py` (12 cases: transient retry, security never retried, limit enforced, 7-way classification) |
| G10 | At least one real task independently verified | PASS | ADF-W3-001: `evidence/ADF-W3-001/` holds a PASSED run (exit 0) and a FAILED run (exit 2), both bound to the task id and criterion ids |

## Capstone — ADF-W3-001 "Implement Evidence Collection"

| AC | Criterion | Verification | Result |
|---|---|---|---|
| AC-W3-001 | Execute an approved verification command | `tests/test_harness_evidence.py::test_approved_command_passes_and_records_exit_code`, `::test_unapproved_executable_is_refused` | PASS |
| AC-W3-002 | Store the real exit code | evidence `3922612c…` exit 0; `::test_failing_command_is_recorded_as_failed` | PASS |
| AC-W3-003 | A failing command is recorded FAILED | evidence `9e999117…` exit 2, status FAILED | PASS |
| AC-W3-004 | Evidence is bound to a Task ID | every record carries `task_id=ADF-W3-001`; `::test_task_id_is_required` | PASS |

## Deviations

1. `CLAUDE.md` unchanged (protected-file approval timed out); proposed text staged
   for review instead of bypassing the guard.
2. `tests/test_harness_evidence.py` instead of the page's `tests/test_evidence.py`,
   which already holds Week 1's domain-model tests.
3. Docker build requires `DOCKER_BUILDKIT=0` in this nested WSL environment
   (BuildKit cannot create its cgroup); the resulting image is unaffected.
4. The compose command adds `-p no:cacheprovider` so pytest can run with a
   read-only root filesystem.

## Not executed here

- A live Claude Code session loading the hooks, skills and subagents (the config
  and guard script are tested as files/processes, not through `claude` itself).
- Real GitHub / production MCP servers; `adf-readonly` is a local stdio server.
