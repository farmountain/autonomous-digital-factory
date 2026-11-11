# Week 3 closure — runtime verification

Date: 2026-11-11
Runtime: Claude Code v2.1.319, model `deepseek-flash` via the DeepSeek
Anthropic-compatible endpoint
Repo HEAD when the runs started: 43d83db (this commit adds the artifacts)

The point of this pass was the third completion state the review named:
runtime behavior verified, not only artifact implemented and component verified.

## Closure items

| ID | Item | Result | How it was verified |
|---|---|---|---|
| W3-C01 | Approve and write CLAUDE.md | PASS | Protected write approved via the tool's approval prompt; `CLAUDE.md` now carries Mission, Architecture Principles (control-plane/runtime boundary), Technology Stack, Workflow, Evidence Requirements, Definition of Done. `tests/test_harness_config.py::test_claude_md_carries_the_week3_context` |
| W3-C02 | Real session loads context and rules | PASS | `claude -p` with `--tools ""` quoted the Mission sentence verbatim and stated the control-plane boundary. A second session cited `.claude/rules/testing.md` unprompted when reporting a test run |
| W3-C03 | Skills and subagents actually callable | PASS | `Skill` tool invoked with `{"skill":"code-review","args":"scripts/guard_command.py"}`; `subagent_stats.by_type = {"security-reviewer": 1}` with 1 spawned, 1 completed, 0 failed, verdict BLOCK on a real defect (substring denylist, default-allow fallthrough) |
| W3-C04 | PreToolUse / PostToolUse fire in a real session | PASS | Same `--allowedTools Bash` for both: `pytest -q tests/test_guard_command.py` executed (10 passed, exit 0); `kubectl delete deployment api` produced a `permission_denials` entry, and the guard returns exit 2 with `ADF POLICY DENIED: Command requires an approved workflow.`; PostToolUse wrote `evidence/tool_events.jsonl` for a `Write` call with the session id |
| W3-C05 | Three independent attempts, history kept | PASS | `evidence/ADF-W3-001/provenance.json`: 3 attempts, 3 distinct execution ids, 3 distinct evidence ids, all bound to commit 43d83db; attempt 2 recorded FAILED (exit 2) and moved REPLANNING, attempt 3 ACCEPTED. Each execution has its own JSON file; nothing overwritten |
| W3-C06 | Timeout and refused commands | PASS | `collect_evidence --timeout 1` on a sleeping command -> status FAILED, exit 124, stderr `timeout after 1.0s`; `sh` refused with `ValueError: Executable 'sh' is not allowlisted.` |
| W3-C07 | Final report with PASS / PARTIAL / NOT TESTED | PASS | This file |

## What the runtime runs proved that the unit tests could not

- The hook is not just configured: with `Bash` allowed by the permission layer,
  the blocked command was denied and the allowed one executed, so the difference
  comes from the hook, not from permissions.
- Skills are discoverable by the runtime and invoked by name.
- A subagent is spawned by the runtime (`spawned: 1`), not simulated.
- CLAUDE.md content reaches the model verbatim.

## Still NOT TESTED

1. Force-push exercised against a live remote. The guard denies the pattern and
   the denial path is proven with `kubectl`, but no real remote push was tried.
2. GitHub MCP and any production MCP server (registry marks production disabled;
   `adf-readonly` reads local JSON only).
3. Nine of the page's "10 engineering tasks" — only ADF-W3-001 exists.
4. Evidence authenticity. SHA-256 detects modification, not fabrication.
   Trusted executor identity, execution-id signing or remote attestation remain
   future work (the same gap Week 1 documented as Experiment B).
5. A live session driving the full `/implement-task` -> four subagents chain end
   to end. One subagent (security-reviewer) and one skill (code-review) were
   exercised; the full chain was not.

## Follow-up (same day)

The security-reviewer's BLOCK verdict on `scripts/guard_command.py` was accepted
and fixed: the substring denylist was replaced by a parsed, default-deny policy
(v2.0.0). See `44-guard-default-deny.md`. The three-attempt run above is kept
unchanged as the standing provenance baseline; the reusable fixture lives in
`scripts/provenance_fixture.py` with its regression test, and a fresh baseline
was generated under `evidence/provenance-baseline/`.

## Notes

- The skill run ended at max turns (exit 1) after the skill finished; the
  invocation and its tool calls are in the stream-json trace.
- `evidence/hook_probe.txt` is the file the PostToolUse experiment created; it
  is kept as the probe artifact.
