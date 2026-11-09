# Week 1 Acceptance — ADF Core v0.1

Run date: 2026-11-09 (WSL2 / Fedora Linux 43, kernel 6.6.87.2-microsoft-standard-WSL2)
Host toolchain: Python 3.14.7, git 2.56.0, Docker 29.9.3, Compose v5.7.0

Every row below is backed by a file in this directory. Nothing here is a
narrative claim: each item names the command that produced it and the file
that holds the raw output.

## Final verdict

| Gate | Result | Evidence |
|---|---|---|
| Tests | 65 passed, 0 failed | `03-quality-gates.txt`, `09-ci-local-simulation-after-fix.txt` |
| Statement coverage | 100% (103/103) | `03-quality-gates.txt` |
| Branch coverage | 100% (10/10) | `03-quality-gates.txt` |
| Ruff lint | clean | `09-ci-local-simulation-after-fix.txt` |
| Ruff format | 19 files clean | `09-ci-local-simulation-after-fix.txt` |
| Workflow lint (actionlint) | exit 0 | `07-ci-workflow-lint.txt` |
| PostgreSQL | 17.11 reachable, `SELECT 1` -> `(1,)` | `05-postgres.txt` |
| Secrets in git | 0 | `10-repo-structure.txt` + `.gitignore` |

## Official acceptance checklist

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Repository — directory structure, README, git init | PASS | `10-repo-structure.txt` (tree, 34 tracked files, 2 commits) |
| 2 | Python environment — repeatable install | PASS | `01-install.txt`; `09-ci-local-simulation-after-fix.txt` installs from a fresh clone |
| 3 | Task Model — strong typing, field constraints | PASS | `src/adf/models/task.py`; `tests/test_task.py` (9 cases) |
| 4 | Artifact Model — >= 5 digital asset kinds | PASS | `ArtifactKind` has 9 kinds; `tests/test_artifact.py` (17 cases) |
| 5 | Evidence Model — subject + result binding | PASS | `src/adf/models/evidence.py`; `tests/test_evidence.py` (8 cases) |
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
