# Section 14 — Claude Code harness baseline (two-arm experiment)

Run date: 2026-11-10
Model: `deepseek-flash` (DeepSeek-V4.1-Flash) via Claude Code 2.1.319,
routed through `https://api.deepseek.com/anthropic`
Host: WSL2 / Fedora 43, Python 3.14.7

## Question

The handout asks for the same feature implemented twice — once with no explicit
acceptance criteria, once with acceptance criteria, a data contract and state
invariants — and a comparison of correctness, test completeness, number of
edits, missed requirements and rework time.

## Method

Both arms received the same feature request and the same public API surface
(`adf_task` exporting `TaskStatus, Task, Evidence, EvidenceResult, EvidenceType,
transition_task, can_retry`). The arms differ only in specification detail:

- **Arm A** (`prompt-a.txt`): field list and statuses, no acceptance criteria,
  no contract constraints, no transition table, no invariants.
- **Arm B** (`prompt-b.txt`): frozen/extra=forbid model, exact field constraints,
  the 11-edge transition table, the evidence gate and failure-reason rules, the
  retry bound, the string-target typing rule, 12 numbered acceptance criteria,
  and the instruction to test every criterion.

Both ran in empty directories with `--permission-mode bypassPermissions
--max-turns 40`, first pass only, no human intervention.

Scoring is done by an independent oracle (`oracle/contract_check.py`, 13
behavioural checks) that imports each arm's package. The oracle encodes the
contract given to Arm B; it was corrected once (see "Measurement fairness")
after the first scoring pass.

## Results

| Metric | Arm A (no AC) | Arm B (AC + contract) |
|---|---|---|
| Oracle checks passed | 11/13 (85%) | **13/13 (100%)** |
| Oracle checks under the arm's own evidence signature | 13/13 | 13/13 |
| Test functions written | 21 | 34 |
| Test cases executed | 32 passed | 107 passed, 11 skipped |
| `pytest` runs out of the box | **No** — `ModuleNotFoundError: adf_task` | Yes |
| Files produced | 5 | 7 |
| Agent turns | 16 | **11** |
| Wall clock | 181.5 s | **81.7 s** |
| Cost | $0.6501 | **$0.3650** |
| Missed specified requirements | 2 | **0** |
| Rework required | 2 fixes | none |

## What each arm got wrong

Arm A (no acceptance criteria):

1. `transition_task(..., evidence=...)` accepts a **single** `Evidence`
   (`Evidence | Mapping | None`), not the list the specified contract implies.
   Both oracle failures (`happy_path`, `accepted_terminal`) are this signature
   mismatch, not an invariant violation — with its own interface all 13
   behavioural checks pass.
2. Its test suite cannot run from the delivered state: `pyproject.toml` has
   `testpaths` but no `pythonpath`, so `pytest` fails at collection with
   `ModuleNotFoundError: adf_task`. `PYTHONPATH=. pytest` → 32 passed.

Its invariants were otherwise correct: closed whitelist, evidence gate, failure
reason, retry bound, typed status.

Arm B (with AC + contract): no missed requirement; 13/13 oracle. The 11 skipped
tests are parametrised cases annotated "whitelisted transition covered
elsewhere", not suppressed failures.

## Measurement fairness

First scoring pass gave Arm A 4/13 because the oracle constructed `Task(title=...)`
and Arm A makes `description` required — a detail only Arm B was told. The
oracle now passes `description` explicitly, since both arms were told the field
exists. The re-score above is the fair one.

The two remaining Arm A failures are a genuine contract divergence (evidence
signature), and are reported as such rather than folded into "invariant
violations".

## Observations for Harness Engineering

- The explicit contract did not just improve correctness, it made the run
  **cheaper and shorter**: 11 turns / 82 s / $0.37 versus 16 turns / 181 s /
  $0.65. The vague arm spent its extra turns choosing an interface and then
  debugging its own packaging.
- The failure mode of the unspecified arm was **interface and packaging**, not
  business logic: the invariants it inferred were right. This is the class of
  defect a harness catches with a contract, not with more tests.
- "Tests written" is not "tests runnable": Arm A shipped 21 test functions that
  the delivered project could not execute without an undocumented env var.

## Threats to validity

- Single sample per arm; no repetition, so variance is unknown.
- Arm A ran concurrently with Arm B against the same API, which may have
  inflated its wall clock and cost. Turn count is the more robust edit metric.
- One model (deepseek-flash). Results should not be generalised to stronger
  models without re-running.
- The oracle encodes the contract given to Arm B; it measures conformance to
  that contract, not general engineering quality.

## Reproduce

```bash
cd docs/evidence/34-harness-baseline
# arms are preserved verbatim, including their own tests and pyproject
PYTHONPATH=armA ../../../.venv/bin/python oracle/contract_check.py
PYTHONPATH=armB ../../../.venv/bin/python oracle/contract_check.py

cd armB && ../../../.venv/bin/pytest -q      # 107 passed, 11 skipped
cd ../armA && PYTHONPATH=. ../../../.venv/bin/pytest -q   # 32 passed
```

Raw agent results: `armA-result.json`, `armB-result.json`.
Prompts: `prompt-a.txt`, `prompt-b.txt`.
