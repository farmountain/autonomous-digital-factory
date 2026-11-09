# Week 1 Acceptance — ADF Core v0.1

Run date: 2026-11-09 (WSL2 / Fedora Linux 43, kernel 6.6.87.2-microsoft-standard-WSL2)
Host toolchain: Python 3.14.7, git 2.56.0, Docker 29.9.3, Compose v5.7.0

Every row below is backed by a file in this directory. Nothing here is a
narrative claim: each item names the command that produced it and the file
that holds the raw output.

## Final verdict

| Gate | Result | Evidence |
|---|---|---|
| Tests | 66 passed, 0 failed | `03-quality-gates.txt`, `09-ci-local-simulation-after-fix.txt`, `13b-model-conformance.txt` |
| Statement coverage | 100% (103/103) | `03-quality-gates.txt` |
| Branch coverage | 100% (10/10) | `03-quality-gates.txt` |
| Ruff lint | clean | `09-ci-local-simulation-after-fix.txt` |
| Ruff format | 22 files clean | `13b-model-conformance.txt` |
| Workflow lint (actionlint) | exit 0 | `07-ci-workflow-lint.txt` |
| Workflow execution (act, real runner) | push + pull_request green; 3 negative controls red | `15`-`19` |
| Section 5 spec conformance | 4/4 clauses | `13b-model-conformance.txt` |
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
| 10 | CI — Actions runs tests and lint | PASS (committed, not yet executed on GitHub) | `.github/workflows/ci.yml`; `07-ci-workflow-lint.txt`; `09-ci-local-simulation-after-fix.txt` |
| 11 | ADR — at least 2 records | PASS | `docs/adr/ADR-001-*.md`, `docs/adr/ADR-002-*.md` |
| 12 | Adversarial Testing — 5 experiments | PASS | `tests/test_adversarial.py` |

Note on item 10: the workflow is committed and lints clean, and the exact job
steps pass from a fresh clone of HEAD. It has not executed on GitHub because
the repository has no remote; pushing is a user decision, not something this
run can honestly claim.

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

## CI acceptance conditions (spec section 9)

Validated two ways: static analysis of the committed workflow, and execution of
the real workflow with `act` (nektos/act v0.2.97, image
`catthehacker/ubuntu:act-latest`, Python 3.12.16 inside the runner). `act`
executes the same steps on the same runner image GitHub uses; it is not
GitHub's trigger service, so the remote half is listed separately.

| Spec condition | Result | Evidence |
|---|---|---|
| Push to `main` triggers CI | PASS locally (`act push`) / PENDING on GitHub | `15-gha-act-push-success.txt`; trigger declared in `14-gha-triggers-audit.txt` |
| Pull request triggers CI | PASS locally (`act pull_request`) / PENDING on GitHub | `19-gha-act-pull-request.txt` |
| Failing test fails the pipeline | PASS (exit 1, `Failure - Main Test`) | `16-gha-act-failing-test.txt` |
| Lint error fails the pipeline | PASS (exit 1, `Failure - Main Lint`, E402) | `17-gha-act-lint-failure.txt` |
| Format error fails the pipeline | PASS (exit 1, `Failure - Main Format check`) | `18-gha-act-format-failure.txt` |
| Green CI not achievable by ignoring failures | PASS (0 suppression patterns; all negative runs propagate exit 1) | `14-gha-triggers-audit.txt`, `16`-`18` |

Why the GitHub half is pending: the repository
`farmountain/autonomous-digital-factory` was created empty, but the available
token carries scopes `gist, read:org, repo` and GitHub refuses any push that
creates `.github/workflows/ci.yml` without `workflow` scope (recorded verbatim
in `20-gha-github-push-blocked.txt`). The Contents API enforces the same rule.
Completing the remote run needs a token with `workflow` scope, or the file
added once through the web UI.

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
- Retry policy is a counter, not a budget model (cost/risk/time come later).

## Reproduce

```bash
cd /home/user/autonomous-digital-factory
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

ruff check . && ruff format --check .
pytest --cov=adf --cov-branch --cov-report=term-missing
python scripts/verify_models.py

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
