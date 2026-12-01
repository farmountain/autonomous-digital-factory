# Claude Code execution proof — 2026-12-01

Five claims were previously unproven. Each is now backed by a recorded session id
and a replayable command. Raw outputs live in `evidence/claude-code/`.

Environment: Claude Code 2.1.319. Default routing is DeepSeek
(`ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic`, model deepseek-flash).
Anthropic routing was tested by unsetting those overrides and using the OAuth
session (`claude auth status`: firstParty).

## 1. Claude Code executes an ADF implementation task end to end — PROVEN

| Item | Value |
|---|---|
| Task | `CLAUDE-EXEC-1` (docs/planning/tasks/CLAUDE-EXEC-1.md) |
| Session | `3d197a2c-6156-41fe-a620-570f3d0b23b9` |
| Turns / cost | 29 / $0.3079 |
| Artifact | `src/adf/ops/retry.py`, `tests/plan/test_retry.py` |
| Agent's own run | 6 tests passed; ruff and format clean |
| Independent re-run by ADF | 6 tests passed; ruff rc=0; format rc=0 |

Evidence: `evidence/claude-code/claude-exec-1-session.json`, hook events in
`evidence/tool_events.jsonl` for the same session id.

## 2. Hooks gate a real implementation run — PROVEN

Session `f7afc3b8-e75f-4f0e-9879-88a56a42cd64` attempted
`git status --output=/tmp/x`. The settings permission allowed `Bash(git status *)`,
so the command reached the PreToolUse guard, which denied it:

    PreToolUse:Bash hook error: [python scripts/guard_command.py]:
    ADF POLICY DENIED: Flag --output=/tmp/x is not approved for git.

The denial is recorded with the session id in
`evidence/hook_denials.jsonl`; the session transcript is
`evidence/claude-code/hook-deny-session.json`.

In the implementation session the same hooks allowed the accepted commands
(pytest, ruff, edits) and recorded five PostToolUse Write/Edit events. Guard unit
tests: 45 passed (`tests/test_guard_command.py`, `tests/test_harness_config.py`).

## 3. CEC controller drives a live Claude Code session — PROVEN

`scripts/adf_cec_live.py` builds the workflow, invokes Claude Code, then executes
the acceptance commands itself and asks the controller for the verdict.

| Item | Value |
|---|---|
| Session | `1260d6cd-b0f9-46bc-8607-7497e3ed2a78` |
| Turns / cost | 23 / $0.2560 |
| Gates | pytest, ruff check, ruff format — all passed |
| Decision | ACCEPT, route `commit`, workflow state `VERIFIED` |
| Events | 6 transitions, 1 decision, 1 verification transition |

Evidence: `evidence/claude-code/cec-live-claude-exec-1.json`.
Unit tests: `tests/plan/test_w13_live.py` (4 passed) include failed-acceptance
REJECT and session-error cases.

## 4. ADF-50 executed through Claude Code — PROVEN (measured, not perfect)

`scripts/adf50_live.py` runs all 50 tasks as live Claude Code sessions with tools
disabled; ADF validates the returned plan contract (schema, acyclic graph, every
predecessor declared, every acceptance criterion covered, evidence present).

| Pass | n | Accepted | Notes |
|---|---|---|---|
| First pass | 50 | 46 | 4 CLI transport exits (`claude exited 1`), no model response |
| Retry of the 4 | 4 | 4 | bounded retry added; all parsed and accepted |
| Effective | 50 | 50 | 46 first-pass + 4 retried |

First-pass rate 0.92, Wilson 95% [0.812, 0.968]; cost $2.746. Retry cost $0.246.
Model: deepseek-flash. Records include one session id per call.
Evidence: `evidence/claude-code/adf50-live.json`,
`evidence/claude-code/adf50-retry-4.json`.

This measures plan-contract acceptance, not whether a human reviewer would call
the plans good. The four transport failures are reported, not hidden.

## 5. Anthropic model usage — PROVEN

| Probe | Session | Model | Result |
|---|---|---|---|
| Single completion | `fb127355-0cc8-47bd-b627-5ed7787ec005` | claude-sonnet-4-5-20250929 | `ANTHROPIC_OK`, $0.0178 |
| ADF-50 subset | 3 sessions | claude-sonnet-4-5-20250929 | 3/3 accepted, $0.218 |

Evidence: `evidence/claude-code/anthropic-model-proof.json`,
`evidence/claude-code/adf50-anthropic-3.json`.

Default ADF execution still routes to deepseek-flash. Anthropic is reachable and
was exercised, but it is not the configured default.

## Reproduce

    cd /home/user/autonomous-digital-factory
    PATH=.venv/bin:$PATH python scripts/adf_cec_live.py \
      --cwd /home/user/adf-cec-live \
      --evidence evidence/claude-code/cec-live-claude-exec-1.json
    PATH=.venv/bin:$PATH python scripts/adf50_live.py \
      --evidence evidence/claude-code/adf50-live.json
    PATH=.venv/bin:$PATH python scripts/adf50_live.py \
      --only ADF50-01-a,ADF50-01-b,ADF50-01-c \
      --model claude-sonnet-4-5-20250929 --anthropic \
      --evidence evidence/claude-code/adf50-anthropic-3.json

Worktrees used for isolation: `/home/user/adf-claude-exec` (discarded after
evidence capture) and `/home/user/adf-cec-live` (artifact merged into main).

## Limits that remain

- ADF-50 acceptance is structural and deterministic; it does not grade plan
  quality, cost or schedule realism.
- Only 3 of 50 ADF-50 tasks were run on an Anthropic model; the 50-task run used
  deepseek-flash through the Claude Code harness.
- Hooks are a command policy layer, not an OS sandbox; container isolation and
  permissions remain separate controls.
- The CEC controller owns state and verdict; the model still writes the code, so
  the usual review and test gates remain mandatory.
