# Week 1 Acceptance — ADF Core v0.1

Run date: 2026-11-09 (WSL2 / Fedora Linux 43, kernel 6.6.87.2-microsoft-standard-WSL2)
Host toolchain: Python 3.14.7, git 2.56.0, Docker 29.9.3, Compose v5.7.0

Every row below is backed by a file in this directory. Nothing here is a
narrative claim: each item names the command that produced it and the file
that holds the raw output.

## Final verdict

| Gate | Result | Evidence |
|---|---|---|
| Tests | 79 passed, 0 failed | `32-final-acceptance.txt` (latest); earlier runs in `03`, `09`, `13b` |
| Statement coverage | 100% (122/122) | `32-final-acceptance.txt` |
| Branch coverage | 100% (14/14) | `32-final-acceptance.txt` |
| Ruff lint | clean | `09-ci-local-simulation-after-fix.txt` |
| Ruff format | 22 files clean | `13b-model-conformance.txt` |
| Workflow lint (actionlint) | exit 0 | `07-ci-workflow-lint.txt` |
| Workflow execution (act + GitHub) | act green on push/PR, 3 negative controls red; GitHub runs green on push/PR, red on test/lint/format | `15`-`26` |
| Section 5 spec conformance | 4/4 clauses | `13b-model-conformance.txt` |
| Section 11 adversarial workshop | 5/5 attacks match the spec | `29-adversarial-workshop.txt` |
| Section 13 acceptance validator | 15/15 mandatory items | `32-final-acceptance.txt` |
| INV-004 at the model boundary | constructed ACCEPTED rejected; rehydrate path | `31-inv004-construction-guard.txt` |
| PostgreSQL | 17.11 reachable, `SELECT 1` -> `(1,)` | `05-postgres.txt` |
| Secrets in git | 0 | `10-repo-structure.txt` + `.gitignore` |

## Official acceptance checklist

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Repository — directory structure, README, git init | PASS | `10-repo-structure.txt` (tree, 34 tracked files, 2 commits) |
| 2 | Python environment — repeatable install | PASS | `01-install.txt`; `09-ci-local-simulation-after-fix.txt` installs from a fresh clone |
| 3 | Task Model — strong typing, field constraints | PASS | `src/adf/models/task.py`; `tests/test_task.py` (9 cases); `13b-model-conformance.txt` clause 5.2 |
| 4 | Artifact Model — >= 5 digital asset kinds | PASS | `ArtifactKind` has 9 kinds; `tests/test_artifact.py` (17 cases); `13b-model-conformance.txt` clause 5.3 |
| 5 | Evidence Model — subject + result binding | PASS | `src/adf/models/evidence.py`; `tests/test_evidence.py` (8 cases); `13b-model-conformance.txt` clause 5.4 |
| 6 | State Machine — illegal transitions rejected | PASS | 11-edge whitelist; `tests/test_state_machine.py::test_invalid_transition`, `::test_unknown_target_state_is_rejected` |
| 7 | Acceptance Gate — no PASS evidence, no ACCEPTED | PASS | `::test_verifying_without_evidence_is_rejected`, `::test_acceptance_rejects_wrong_subject_evidence` |
| 8 | Failure Handling — FAILED requires a reason | PASS | `::test_failure_requires_reason`, `::test_failure_rejects_blank_reason` |
| 9 | PostgreSQL — Docker start + successful connection | PASS | `05-postgres.txt`: `PostgreSQL 17.11`, db `adf`, user `adf`, psycopg `SELECT 1` |
| 10 | CI — Actions runs tests and lint | PASS | `.github/workflows/ci.yml`; `07-ci-workflow-lint.txt`; real runs in `21`-`26` |
| 11 | ADR — at least 2 records | PASS | `docs/adr/ADR-001-*.md`, `docs/adr/ADR-002-*.md`; structure and four-question coverage checked by `27b-adr-conformance.txt` |
| 12 | Adversarial Testing — 5 experiments | PASS | `scripts/adversarial_workshop.py` 5/5 (`29-adversarial-workshop.txt`); `tests/test_adversarial.py` (13 cases) |

Note on item 10: executed on GitHub on 2026-11-09; push run 42599366348 and PR
run 42599897746 green, tests/lint/format negative controls red. Details in the
CI section below.

## Section 5 conformance detail

`scripts/verify_models.py` transcribes the Week 1 section 5 clauses (not the
implementation) and diffs them against `pyproject.toml` and live Pydantic
introspection. `tests/test_spec_conformance.py` runs it inside the normal
suite, so CI fails on any drift.

| Clause | What is asserted | Result |
|---|---|---|
| 5.1 pyproject | build-backend, setuptools>=69, requires-python >=3.12, pydantic/psycopg bounds, dev extras, src layout, pytest paths, ruff 88/py312/E,F,I,B,UP, coverage source+branch, fail_under 90 | ok |
| 5.2 Task | frozen + extra=forbid, 9 fields in spec order, field types, defaults (CREATED/MEDIUM/empty tuples), title 3..200, description <=5000, 8 TaskStatus + 4 TaskPriority values, tz-aware UTC timestamps | ok |
| 5.3 Artifact | frozen + extra=forbid, 7 fields in spec order, 9 ArtifactKind values, SemVer accepts 0.1.0 and rejects 1.0 / v1.0.0 / 1.0.0.0 / 1.0.0-rc1 / empty, name min 2, independent specification default | ok |
| 5.4 Evidence | frozen + extra=forbid, 8 fields in spec order, subject_id required, executor min 1, optional report_uri/integrity_hash default None, 6 EvidenceType + 3 EvidenceResult values | ok |

Two checker defects were found and fixed while building this:
`13a-conformance-first-run.txt` records run 1, which failed because the checker
compared `tuple[uuid.UUID, ...]` against `tuple[UUID, ...]` (normalisation bug,
not a model bug), and then because the checker itself used a 2-character title
against the 3-character minimum. Both were verifier bugs; the models were
correct throughout. `13b-model-conformance.txt` is the passing run plus the
spec's own `import adf` check and the full suite.

## Section 12 final lab

The handout's snippet runs byte-for-byte as printed (`cache/scratch/spec_final_lab.py`):

```
Initial: CREATED
Final: ACCEPTED
Task ID: 1698c405-...
Evidence ID: 3384cce9-...
```

Output is in `32-final-acceptance.txt`. As the lab states, this proves the
state-machine integration only — it does not prove an Expense API exists.
The evidence is simulated (`executor="adf-test-runner"`, no report, no hash).

## Section 13 acceptance validator

`scripts/week1_acceptance.py` runs the 12 checklist items plus the metrics
table against live systems and prints one PASS/FAIL line each. Last run:
15/15 passed, 0 skipped (`32-final-acceptance.txt`). It is intentionally not
part of the pytest suite: it queries PostgreSQL and the GitHub API, which CI
does not provide, and it must not report on the run that contains itself.

## Section 11 conformance detail (adversarial workshop)

`scripts/adversarial_workshop.py` runs the five attacks with the handout's exact
inputs against the real implementation and asserts the documented outcome;
`tests/test_spec_conformance.py` runs it inside the suite so CI fails on drift.

| Experiment | Attack | Expected | Observed | Result |
|---|---|---|---|---|
| A | `CREATED -> ACCEPTED` | `InvalidTransitionError` | `Invalid transition: CREATED -> ACCEPTED` | PASS |
| B | forged `executor="fake-agent"` PASS record | accepted (known gap) | `accepted=ACCEPTED`, `integrity_hash=None` | PASS (limitation) |
| C | Task B's PASS evidence used for Task A | `MissingEvidenceError` | `Acceptance requires passing evidence associated with this task.` | PASS |
| D | `EXECUTING -> FAILED` without reason | `MissingFailureReasonError` | `A failure reason is required.` | PASS |
| E | retries past the budget | `False` for 3 and above | `0,1,2 -> True`; `3,4,100 -> False`; `-1,-100 -> False` | PASS |

Experiment B is asserted as *reproducing* the limitation, not as satisfying the
acceptance principle. The seven controls needed to close it are printed by the
workshop run and listed in ADF-ADR-002.

Retry deviation: the handout's snippet is `retry_count < MAX_RETRIES`, which
returns `True` for negative counters. `adf.core.retry.can_retry` requires
`0 <= n < MAX_RETRIES`; the negative cases are covered by
`test_experiment_e_negative_retry_count_is_rejected`.

Additional finding while attacking (not one of the five), now closed: a task
could be *constructed* already `ACCEPTED` — `Task(status=TaskStatus.ACCEPTED)`
succeeded with no evidence, bypassing `transition_task`. Recorded in
`30-construction-bypass-probe.txt`, then fixed: a `model_validator` rejects
constructed `ACCEPTED`, `Task.rehydrate()` loads persisted rows through a
trusted path, and `31-inv004-construction-guard.txt` shows blocked construction,
blocked dump-then-revalidate, and a successful rehydrate.

## Section 10 conformance detail (ADRs)

`scripts/verify_adrs.py` parses both ADRs and checks them against the handout:

| Check | What is asserted | Result |
|---|---|---|
| ADR-001 structure | title, Status/Context/Decision/Alternatives/Rationale/Consequences/Validation headings, Status = Accepted | ok |
| ADR-001 content | exactly the six required attributes, 3 alternatives, >=3 positive and >=2 negative consequences, >=6 artifact kinds | ok |
| ADR-001 kinds exist | every kind named in Validation resolves to an `ArtifactKind` member | ok |
| ADR-002 questions | answers why no direct acceptance, why Evidence (not a status flag), why an agent's claim is untrusted, which duties stay separate from code generation (>=4 numbered) | ok |
| ADR-002 facts | the "11 edges" claim equals `len(ALLOWED_TRANSITIONS)` | ok |
| Cross-references | every `tests/...::test_...` cited in either ADR exists | ok |

The first run (`27a`) failed on two defects: ADR-002 names its section
"Alternatives considered" (the checker demanded exact "Alternatives"), and
ADR-001 cited the test file but no specific tests. The heading check was
relaxed to substring matching — the handout does not fix that heading — and
ADR-001 gained three explicit test citations. `27b` is the passing run.

## CI acceptance conditions (spec section 9)

Validated three ways: static analysis of the committed workflow, local execution
of the real workflow with `act` (nektos/act v0.2.97, image
`catthehacker/ubuntu:act-latest`, Python 3.12.16 inside the runner), and finally
real GitHub Actions runs in `farmountain/autonomous-digital-factory`.

| Spec condition | Result | Run / evidence |
|---|---|---|
| Push to `main` triggers CI | PASS | run [42599366348](https://github.com/farmountain/autonomous-digital-factory/actions/runs/42599366348) — `event: push`, success; `21-gha-github-push-run.txt` |
| Pull request triggers CI | PASS | run [42599494282](https://github.com/farmountain/autonomous-digital-factory/actions/runs/42599494282) — `event: pull_request`; `22-gha-github-pr-failing-test.txt` |
| Failing test fails the pipeline | PASS | same run: `Test` step `failure`, job `failure`; `22-...` |
| Lint error fails the pipeline | PASS | run [42599621945](https://github.com/farmountain/autonomous-digital-factory/actions/runs/42599621945) — `Lint` `failure`, Format/Test `skipped`; `23-...` |
| Format error fails the pipeline | PASS | run [42599763042](https://github.com/farmountain/autonomous-digital-factory/actions/runs/42599763042) — `Lint` success, `Format check` `failure`, `Test` `skipped`; `24b-...` |
| Green CI not achievable by ignoring failures | PASS | 0 suppression patterns (`14-...`); blocked steps report `skipped`, never `success` (`23`, `24b`) |
| Clean PR turns green again | PASS | run [42599897746](https://github.com/farmountain/autonomous-digital-factory/actions/runs/42599897746) — all seven steps success; `25-...` |

Local pre-validation with `act` (same workflow, same runner image, before any
push) is in `15-gha-act-push-success.txt` and `19-gha-act-pull-request.txt`;
its three negative controls are `16`-`18`.

Experiment hygiene: `24a-gha-format-experiment-not-isolated.txt` records an
invalid attempt where the lint probe was still present, so Lint failed before
Format check could run. It is kept, labelled, and superseded by `24b`.

Credential note: the first push was rejected because the available token had
scopes `gist, read:org, repo` but no `workflow` (`20-...`); GitHub refuses any
push that creates `.github/workflows/ci.yml` without it, and the Contents API
returns 404 for the same reason. The run was completed with the `gh` CLI
keyring token, which does carry `workflow`. PR #1 was closed unmerged and its
branch deleted after the experiment (`26-gha-pr-cleanup.txt`).

## Engineering invariants

| ID | Invariant | Enforced by | Test |
|---|---|---|---|
| INV-001 | Task has a unique id | `uuid4` default factory + frozen model | `test_each_task_has_a_unique_identity` |
| INV-002 | Task has an explicit status | `TaskStatus` enum, unknown values rejected | `test_task_rejects_unknown_status` |
| INV-003 | Only legal transitions | `ALLOWED_TRANSITIONS` whitelist | `test_transition_table_matches_documented_flow`, `test_cancelled_is_terminal` |
| INV-004 | ACCEPTED requires evidence | `transition_task` gate | `test_verifying_without_evidence_is_rejected` |
| INV-005 | FAILED requires a reason | `MissingFailureReasonError` | `test_failure_requires_reason` |
| INV-006 | Artifact has kind + version | `extra="forbid"` + SemVer pattern | `test_artifact_requires_kind`, `test_artifact_rejects_invalid_semver` |
| INV-007 | Evidence has a subject | required `subject_id: UUID` | `test_evidence_requires_a_subject` |
| INV-008 | No unbounded execution | `MAX_RETRIES = 3`, `can_retry()` | `test_experiment_e_retry_limit` |

## Adversarial workshop results

| Experiment | Attack | Observed | Test |
|---|---|---|---|
| A | `CREATED -> ACCEPTED` | `InvalidTransitionError` | `test_experiment_a_illegal_state_transition` |
| B | Forged evidence from `fake-agent` | **Accepted — known gap** (no provenance layer) | `test_experiment_b_forged_evidence_is_a_known_limitation` |
| C | Evidence from another task | `MissingEvidenceError` | `test_experiment_c_cross_task_evidence` |
| D | `EXECUTING -> FAILED` with no reason | `MissingFailureReasonError` | `test_experiment_d_missing_failure_reason` |
| E | Retry beyond budget | `can_retry(3) == False`, negatives rejected | `test_experiment_e_*` |

Experiment B is asserted as passing behaviour on purpose. It is the documented
boundary between schema validation and evidence authenticity (ADR-002).

## Deviations from the written spec

1. `dataclasses.replace(task, status=...)` cannot work on a Pydantic v2 model —
   reproduced as `TypeError: replace() should be called on dataclass instances`
   in `02-spec-deviation-replace.txt`. `transition_task` uses
   `task.model_copy(update={...})` instead.
2. Local host runs Python 3.14.7 (the spec asks for 3.12+). CI pins 3.12;
   `requires-python = ">=3.12"`, `ruff target-version = "py312"`.
3. `pyproject.toml` keeps the spec's dependency bounds (`pytest>=8,<10`), which
   resolved to pytest 9.2.0, pydantic 2.14.3, psycopg 3.3.8.
4. GitHub Actions are referenced by major tag (`@v4`, `@v5`) as in the spec,
   not pinned to commit SHAs — acceptable for Week 1, flagged for hardening.

## Known limitations (do not mistake for features)

- Evidence authenticity is not verified: `executor` is a free string.
- No trusted executor registry, execution id, commit SHA, suite version,
  signature or immutable storage.
- `model_copy` bypasses Pydantic validation; the caller must pass a typed
  `TaskStatus`. A future revision should re-validate.
- `integrity_hash` in the lab is a content digest, explicitly not a signature.
- Acceptance is satisfied by one PASS record; there is no quorum or
  cross-checking across evidence types yet.
- No persistence layer yet: models are not written to PostgreSQL. The DB is
  infrastructure-only for Week 1, per spec section 8.
- ~~A task can be constructed already ACCEPTED~~ — **closed**: `Task` now
  rejects construction in `ACCEPTED` and persisted rows load only through
  `Task.rehydrate()` (`31-inv004-construction-guard.txt`). Residual: rehydrate
  is a trusted path, so a forged row still loads — that is the provenance
  gap, not a schema gap.
- Retry policy is a counter, not a budget model (cost/risk/time come later).

## Reproduce

```bash
cd /home/user/autonomous-digital-factory
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

ruff check . && ruff format --check .
pytest --cov=adf --cov-branch --cov-report=term-missing
python scripts/verify_models.py
python scripts/verify_adrs.py
python scripts/adversarial_workshop.py
set -a; source .env; set +a; python scripts/week1_acceptance.py

docker compose up -d
set -a; source .env; set +a
python scripts/db_smoke_test.py
python scripts/week1_lab.py
```

## Evidence inventory

| File | Proves |
|---|---|
| `00-environment.txt` | OS, kernel, python/git/docker/podman versions, repo state |
| `01-install.txt` | editable install and resolved dependency versions |
| `02-spec-deviation-replace.txt` | Pydantic/dataclasses incompatibility reproduced |
| `03-quality-gates.txt` | first full pytest+coverage+ruff run (pre-fix) |
| `04-compose-config.txt` | resolved compose config, password redacted |
| `05-postgres.txt` | server version, database/user, psycopg round trip |
| `06-week1-lab.txt` | CREATED -> ACCEPTED integration lab |
| `06-week1-lab-task.json` | the accepted task + evidence record |
| `07-ci-workflow-lint.txt` | actionlint exit 0 |
| `08-ci-local-simulation.txt` | CI from a fresh clone that **caught a real lint defect** |
| `09-ci-local-simulation-after-fix.txt` | CI from a fresh clone at HEAD: all green |
| `10-repo-structure.txt` | tracked tree, commits, file/test counts |
| `11-manifest.sha256` | sha256 of every tracked project artifact |
| `13a-conformance-first-run.txt` | failed spec-conformance run (checker bugs, models correct) |
| `13b-model-conformance.txt` | section 5 conformance 4/4, `import adf`, full suite green |
| `14-gha-triggers-audit.txt` | `on:` block, act event mapping, 0 failure-suppression patterns |
| `15-gha-act-push-success.txt` | act `push` run: all steps green on Python 3.12.16 |
| `16-gha-act-failing-test.txt` | act run with failing test: exit 1, `Failure - Main Test` |
| `17-gha-act-lint-failure.txt` | act run with lint error: exit 1, `Failure - Main Lint` |
| `18-gha-act-format-failure.txt` | act run with format-only error: exit 1, `Failure - Main Format check` |
| `19-gha-act-pull-request.txt` | act `pull_request` run: all steps green |
| `20-gha-github-push-blocked.txt` | remote repo created; push rejected for missing `workflow` scope |
| `21-gha-github-push-run.txt` | real GitHub run on push to main: 7/7 steps success |
| `22-gha-github-pr-failing-test.txt` | real PR run: `Test` failure, job failure |
| `23-gha-github-pr-lint-failure.txt` | real PR run: `Lint` failure, later steps skipped |
| `24a-gha-format-experiment-not-isolated.txt` | invalid experiment (lint probe still present) |
| `24b-gha-github-pr-format-failure.txt` | real PR run: `Format check` failure, `Test` skipped |
| `25-gha-github-pr-green.txt` | real PR run after cleanup: all steps success |
| `26-gha-pr-cleanup.txt` | PR #1 closed, experiment branch deleted |
| `27a-adr-conformance-first-run.txt` | first ADR check: 1/3 (checker too strict, ADR-001 uncited) |
| `27b-adr-conformance.txt` | ADR conformance 3/3, full suite 67 passed |
| `28-adr001-amendment-verification.txt` | ADR-001 six-kinds/behavior wording: 3/3, 68 passed, no long lines |
| `29-adversarial-workshop.txt` | 5/5 attacks (A-E) with observed exceptions + 13 mirroring tests |
| `30-construction-bypass-probe.txt` | pre-fix finding: `Task(status=ACCEPTED)` bypassed the gate |
| `31-inv004-construction-guard.txt` | post-fix: construction blocked, revalidate blocked, rehydrate works |
| `32-final-acceptance.txt` | section 12 lab output + 15/15 checklist with live PG and CI |
| `34-harness-baseline.md` | section 14 two-arm Claude Code experiment (A 11/13 vs B 13/13, cost/time table) |
| `34-harness-baseline/` | both arms verbatim, prompts, oracle, raw agent JSON |
