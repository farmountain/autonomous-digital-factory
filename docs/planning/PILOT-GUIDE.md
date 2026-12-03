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
| Hooks | yes | `.claude/settings.json`: Bash guard + protected-path hook |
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

Exit 0 means controller ACCEPT, scope clean and cost inside the cap. Exit 1
means at least one of those failed; the evidence still records what happened.

## 5. Pass criteria

- Controller decision ACCEPT after running the acceptance commands itself.
- `scope_ok`: agent-changed paths are a subset of `allowed_paths`. Harness files
  (`evidence/hook_denials.jsonl`, `evidence/tool_events.jsonl`) are recorded
  separately, not counted as agent edits.
- `cost_ok`: session cost within `cost_cap_usd`.
- Evidence contains: spec + prompt digests, session id, model, commit/dirty, turns,
  duration, cost, gate exit codes, changed paths, artifact hashes, harness-log
  hashes, scope and cost verdicts. Cost is enforced after the session; the turn
  and wall-clock caps bound the run before it starts.

## 6. Safety controls in force

- Worktree isolation; the main tree is untouched.
- Bash guard denies unapproved commands; protected-path hook denies edits to
  `.claude`, the gate runner, guard/protect hooks, plan manifest, evidence, CI.
- Tool allowlist and `acceptEdits`; no network or package installs by rule.
- ADF runs acceptance itself; verdict text in the session is ignored.
- Denials are logged with the session id; they are not scope violations.

## 7. First pilot result — PILOT-001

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

## 8. Pilot types

| Type | What runs | Inputs |
|---|---|---|
| Engineering (this pilot) | Claude Code changes code; ADF verifies | spec YAML, worktree, acceptance commands |
| Operations | Deterministic invoice-to-pay; no model | invoice case, approval contract, PO/receipts, ERP adapter, tenant, policy version, outcome contract |
| Full-stack | Claude Code proposes/executes; ADF runs the business flow | both sets above, plus a business KPI and evidence refs |

Do not merge a pilot artifact automatically. Review the branch, then merge.
