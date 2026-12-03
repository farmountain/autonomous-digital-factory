# ADF + Claude Code pilot guide (2026-12-03)

A pilot is one approved task, executed in one isolated worktree by a live Claude
Code session, with ADF running the acceptance commands itself and recording one
evidence file. The model's report is never the verdict.

## 1. Required inputs

| Input | Required | Example |
|---|---|---|
| Base commit | yes | `1e8d06e` (worktree created from it) |
| Task spec YAML | yes | `pilot/tasks/PILOT-001.yaml` |
| Isolated worktree | yes | `/home/user/adf-pilot-001b`, branch `pilot/PILOT-001b` |
| Allowed paths | yes | two files, source + test |
| Acceptance commands | yes | pytest test file, ruff check, ruff format --check |
| Runtime | yes | Claude Code 2.1.319, endpoint `api.deepseek.com`, model `deepseek-flash`, OAuth/API auth |
| Hooks | yes | Bash guard, protected-path hook, and TDD gate (`ADF_TDD_ENFORCE=1`) |
| Tool allowlist | yes | `Read,Write,Edit,Bash,Glob,Grep`, `acceptEdits` |
| Budget | yes | max turns, timeout, cost cap (PILOT-001: 25 turns, 600 s, $1.00) |
| Evidence path | yes | `evidence/pilot/PILOT-001.json` |
| Controller policy | yes | CEC workflow; ACCEPT/REJECT/BLOCK/REVIEW routing |
| Business fixtures (operations pilot only) | conditional | invoice case, approval, PO/receipts, ERP adapter, tenant context, outcome contract |

## 2. Task spec schema

    id: PILOT-001                     # unique
    title: ...                        # human name
    requirement: R-CLOCK-1            # traceable requirement
    allowed_paths: [src/..., tests/...]
    acceptance:                       # pytest/ruff only; ADF runs these
      - python -m pytest -q tests/plan/test_pilot_clock.py
      - ruff check src/adf/ops/clock.py tests/plan/test_pilot_clock.py
      - ruff format --check src/... tests/...
    budget: {max_turns: 25, cost_cap_usd: 1.0, timeout_s: 600}
    risk: low
    context: |                        # why the task exists
    interface: |                      # exact API/behaviour expected
    rules:                            # invariants and negative cases
      - ...

## 3. Prompt structure

Every prompt has seven blocks, in this order:

1. Role and task id — "You are the ADF implementer subagent for task X".
2. Requirement and title — traceability.
3. Context — why the change exists.
4. Interface — exact API, types, errors.
5. Allowed paths — only these may be created or modified.
6. Acceptance commands — and the sentence "ADF runs these itself; your claim is
   not the verdict".
7. Rules and report contract — no network, no git writes, no editing the gate,
   tests first, report commands and exit codes, do not invent results.

Template:

    You are the ADF implementer subagent for task {id}.

    Requirement: {requirement}
    Title: {title}

    Context:
    {context}

    Interface:
    {interface}

    Allowed paths (only these may be created or modified):
    {allowed_paths}

    Acceptance commands (ADF runs these itself; your claim is not the verdict):
    {acceptance_commands}

    Rules:
    {rules}
    - Do not edit .claude, scripts, the plan manifest, evidence, CI, or any file
      outside the allowed paths.
    - No network access, no package installs, no git commit/push/checkout.
    - Write the test first, then implement, and run the acceptance commands.
    - Stop when the commands pass. Report changed files and each command's exit
      code; do not invent results.

The runner (`scripts/adf_pilot.py`) builds this from the YAML; the exact prompt
and its digest are stored in the evidence file.

## 4. Run

    PATH=.venv/bin:$PATH .venv/bin/python scripts/adf_pilot.py \
      --spec pilot/tasks/PILOT-001.yaml \
      --worktree /home/user/adf-pilot-001b \
      --branch pilot/PILOT-001b \
      --evidence evidence/pilot/PILOT-001.json

Exit 0 means ACCEPT, scope clean, cost inside the cap, TDD order observed,
independent review accepted and the artifact committed. Exit 1 means at least
one failed; the evidence still records what happened and no artifact commit is
created.

Verify an existing record without mutating it:

    .venv/bin/python scripts/adf_pilot.py --verify-evidence \
      --evidence evidence/pilot/PILOT-003.json

## 5. Pass criteria

- Controller decision ACCEPT after running the acceptance commands itself.
- `scope_ok`: agent-changed paths are a subset of `allowed_paths`. Harness files
  (`evidence/hook_denials.jsonl`, `evidence/tool_events.jsonl`) are recorded
  separately, not counted as agent edits.
- `tdd.red_observed`: test write, then a pytest run that failed (nonzero exit
  recorded by the Bash PostToolUse hook), then the source write. The gate applies
  to every source file, new or existing, in every session; a passing pytest or a
  missing exit code does not count as red.
- Independent review ACCEPT from a different model family, with no S1/S2 issues.
- `artifact_commit`: the artifact is committed on the pilot branch only after all
  of the above; the evidence records the base and artifact commits.
- `cost_ok`: session cost within `cost_cap_usd`, enforced by
  `--max-budget-usd`, not only checked afterwards.
- Evidence contains: spec + prompt digests, session id, model, commit/dirty, turns,
  duration, cost, gate exit codes, changed paths, artifact hashes, harness-log
  hashes, scope and cost verdicts. Cost is enforced after the session; the turn
  and wall-clock caps bound the run before it starts.

## 6. Safety controls in force

- Worktree isolation; the main tree is untouched.
- Bash guard denies unapproved commands with an actionable code:
  `USER_ACTION_REQUIRED` (returned as a native permission `ask`, so the human
  can approve and rerun; headless runs deny with the reason),
  `WRONG_PLATFORM` (do not retry; use the POSIX command), `SHELL_SYNTAX` (retry
  one command per call), `POLICY` (use an approved read/search tool). Read-only
  `ls/cat/grep/head/tail/wc` are allowed with path checks.
- Protected-path hook denies edits to `.claude`, the gate runner, guard/protect
  hooks, plan manifest, evidence and CI.
- TDD hook is always on for all source files; test write → failing pytest →
  source write. The Bash exit code is recorded from Claude's tool response.
- Tool allowlist and `acceptEdits`; no network or package installs by rule.
- ADF runs acceptance itself; verdict text in the session is ignored.
- Denials are logged with the session id; they are not scope violations.

## 7. Pilot results

### PILOT-003 (protocol v2, current)

- Session `0e6fc527-3b34-46cf-8d0b-7f91b5040a5e`, $0.352; review session
  `af7aabf0-fcf8-409a-b11c-c7564ed3642c`, $0.134
- TDD observed from hooks: test write 06:14:19, red pytest 06:14:39, source
  write 06:14:41. A source write before the red run is denied by
  `scripts/tdd_gate.py` when `ADF_TDD_ENFORCE=1`.
- 9 tests pass, ruff clean (ADF re-ran them)
- Independent sonnet review: ACCEPT, 0 issues
- Artifact committed on `pilot/PILOT-003` as `8d38b5fa555d` only after every gate
- `--verify-evidence` returns all true
- Evidence: `evidence/pilot/PILOT-003.json`

### PILOT-001 (historical)

- Session `9817b567-9317-453f-a890-52c718e22b39`, 23 turns, $0.2458
- Model deepseek-flash, endpoint api.deepseek.com, Claude Code 2.1.319
- Changed exactly `src/adf/ops/clock.py` and `tests/plan/test_pilot_clock.py`
- 11 tests pass; ruff check and format pass (ADF re-ran them)
- Decision ACCEPT, workflow VERIFIED, scope clean, cost inside cap
- Artifact committed on branch `pilot/PILOT-001b` (35dc015), not merged
- Independent sonnet review: ACCEPT, 0 issues (`evidence/pilot/PILOT-001-review.json`)
- Binding: artifact hashes, base commit, artifact commit, harness-log hashes
  (`evidence/pilot/PILOT-001-binding.json`)
- Evidence: `evidence/pilot/PILOT-001.json`

## 8. Promotion and abandonment

Promotion is separate from pilot-passed. The user signs off an approval record
(`evidence/pilot/<id>-approval.json`) naming the artifact commit and evidence
hash; only then is the branch merged with `--no-ff` and CI run at the merge
commit.

PILOT-003 was signed off and merged into `main` at `e3ba2d3`; the merge/CI
record is `evidence/pilot/PILOT-003-promotion.json`, and `--verify-evidence`
checks the approval's hash against the evidence file. Future promotions must
wait for CI at the merge SHA; this one used descendant CI because no dispatch
exists for an older SHA. PILOT-002 failed
the TDD gate, had no unique value, and is retained only under the annotated tag
`abandoned/PILOT-002`; its evidence stays as a negative control. PILOT-001 and
PILOT-001b were superseded and are retained as `abandoned/PILOT-001` and
`abandoned/PILOT-001b`; the passed PILOT-003 commit is tagged
`pilot/PILOT-003-passed`.

## 9. Pilot types

| Type | What runs | Inputs |
|---|---|---|
| Engineering (this pilot) | Claude Code changes code; ADF verifies | spec YAML, worktree, acceptance commands |
| Operations | Deterministic invoice-to-pay; no model | invoice case, approval contract, PO/receipts, ERP adapter, tenant, policy version, outcome contract |
| Full-stack | Claude Code proposes/executes; ADF runs the business flow | both sets above, plus a business KPI and evidence refs |

Do not merge a pilot artifact automatically. Review the branch, then merge.
