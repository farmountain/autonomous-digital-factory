# ADF Production Implementation Plan

Date: 2026-12-04 10:37
Baseline: main 8f0f01e, product code anchor 1843d22
Status: PLAN ONLY. No code, cloud, billing or production-approval change is made by this file.

## Goal

Make ADF a governed, deployable and certifiable service — with truthful evidence, enforced repository controls, a signed release artifact, a staging runtime with OIDC/isolation/SLOs/rollback, and a connector SPI that starts with BytePlus — while keeping `production_approval` false until every claim has executable evidence.

## Current context and assumptions

- Repo: `farmountain/autonomous-digital-factory`, private, main at `8f0f01e`; product code anchor `1843d22`.
- Latest Gate A: `85a5a6b` (clean tree, 1,559 tests, 61/61 gated sessions, both E2E PASS). Hook fixes landed after it. Do not say "Gate A passes at HEAD" until Phase 0 re-runs it.
- Main CI success is recorded at `6321f5d` (run 47101304207), not at `8f0f01e`. Confirm a run for HEAD in Phase 0.
- PILOT-004 passed at artifact `eea77e9` on branch `pilot/PILOT-004e`; PR #2 is open, mergeable, CI 47101105140 success, no review decision. Its evidence has a recorded red pytest exit 2.
- PILOT-003 (artifact `8d38b5f`, merged at `e3ba2d3`) is order-only evidence: it has no recorded red exit code. Keep that caveat.
- The pilot reviewer is a model (sonnet), not a human. PR #2 exists as an audit trail, but it is not the design's approval mechanism; the controller merges under a pre-recorded autonomy policy after the evidence gates pass.
- Pilot spend: approved $0.70; actual is about $2.44 (caps for 004/004b/004c plus metered 004d/004e). Reconstruct exact values from CLI logs where available; treat $2.44 as an upper bound.
- Repository governance is not enforced: private repo on the current plan returns 403 for branch protection and rulesets; no LICENSE; no Dependabot; vulnerability/secret/code scanning disabled; actions unpinned; no environments, tags or releases.
- There is no deployable API/worker entrypoint and no migration tool. `docker/Dockerfile` is the test/verifier image, not a product image.
- `docs/production-readiness/assessment-v2.json` says `approved_for_production: false`. Do not change that value in this plan.
- No cloud credentials or billable resources are authorized. Tier 0 (local compose/k3d) proves logic only; certification needs Tier 1 staging with an owner-approved spend cap (D7).
- CodeRabbit is proprietary; free CLI exists, private-repo PR automation is paid. Re-check prices before any purchase.
- Every secret is a handle from BWS or a cloud secret manager. No secret values in files, logs or evidence.

## Architecture and approach

Build a 12-factor service: a FastAPI control API, a worker, a scheduler and a verifier job, all using PostgreSQL, OIDC-derived tenant identity and OpenTelemetry; deploy single-node blue/green first, with Kubernetes as a later packaging change. Terraform owns the infrastructure control plane; runtime connectors own data-plane, identity, AI, secret and audit operations. Review providers (including CodeRabbit) are optional advisory adapters, never the verdict. Evidence is hash-bound, signed where D9 allows, and every phase exit is a command or test, including negative cases.

## Decisions that gate implementation

Record these in `docs/planning/DECISIONS.md` before the dependent phase. Recommended defaults are in the task draft; do not guess.

| ID | Decision | Default | Blocks |
|---|---|---|---|
| D1 | GitHub plan: Pro, Team org, or public | Pro; verify environment protection availability | Phase 1 |
| D2 | License | All-rights-reserved while private; Apache-2.0 only if public | Phase 1 |
| D3 | Runtime target | Single-node blue/green first, 12-factor | Phase 2/3 |
| D4 | Cloud after BytePlus | After ADR-DEPLOY-001; AWS or Azure unless customer dictates | C2+ |
| D5 | CodeRabbit | Free CLI only, disabled, advisory | R2 |
| D6 | Production IdP | Generic OIDC; Keycloak in CI; customer IdP in prod | Phase 3 |
| D7 | Staging infrastructure and spend cap | No spend today; authorize a small VM/cluster | Phase 3 |
| D8 | Production promotion authority | No per-task approver. One owner-signed production policy names who/what may flip production; if solo, the controller evaluates the policy and records it | Phase 4 |
| D9 | Evidence signing | SSH signing for commits/evidence; cosign keyless for images | E4 |
| D10 | Pilot budget policy | Cumulative 2x approved, 3 attempts | E1 |

If a decision is unresolved when its phase starts, stop and ask the owner. Do not invent a license, buy a plan, create cloud resources or enable a paid reviewer.

## Autonomy model — no human in the per-task loop

ADF is the factory, not a human-driven PR queue. The controller executes the plan
end to end; the human sets the policy envelope once and handles only objective
escalations. A human click is not a quality gate and must not be required for
routine implementation.

Levels:

- L0 manual: human edits.
- L1 assisted: agent proposes, human merges. This is the current pilot mode and
  is not the target.
- L2 batch review: agent auto-merges to an integration branch; a human reviews a
  batch, not each task.
- L3 autonomous main: agent auto-merges to main after deterministic gates, CI and
  independent model review. Human handles exceptions only. Target for code.
- L4 autonomous release: auto-deploy within a pre-authorized production policy.
  Requires Phase 3 and Phase 4 evidence; not authorized today.

Pre-authorized policy file: `config/autonomy/policy.yaml`.

```yaml
level: L3
auto_merge:
  enabled: true
  require:
    - controller_accept
    - tdd_red_exit_nonzero
    - scope_ok
    - cost_ok
    - independent_review_accept
    - evidence_verify
    - ci_success
  protected_paths_require_controller: true
escalate_on:
  - S1_finding
  - budget_or_attempt_cap
  - auth_or_credential_required
  - destructive_or_billable_action
  - ambiguous_spec
  - evidence_hash_mismatch
```

Rules:

- The controller is the only writer to protected paths, evidence, tags and
  merges. It is a separate service identity, not the coding agent.
- Auto-merge is allowed only when every `require` item is true and the diff is
  inside the task's allowed paths.
- An S1 finding, budget breach, credential prompt, destructive/billable action,
  ambiguous spec or evidence mismatch always stops the line and notifies the
  owner. Do not retry through it.
- The human role is policy: D1-D10, license/visibility, cloud accounts/spend,
  production policy, and exceptions. Not per-commit approval.
- PRs remain as audit records, but the controller merges them when the policy is
  satisfied. If GitHub's plan cannot provide the required checks, the controller
  uses signed commits + local gates and records the weaker control; it does not
  fall back to a human click.

## Working rules for the implementer

- TDD for every code task: write the failing test, run it, implement the minimum, run it, commit.
- One task = one commit. Commit style: `feat(phase-N): ...`, `fix(...)`, `test(...)`, `docs(...)`, `chore(evidence): ...`.
- Commands assume repo root `/home/user/autonomous-digital-factory` and `.venv/bin/python`.
- Run `ruff check src tests scripts` and `ruff format --check src tests scripts` before each code commit.
- Never put a real secret in a test. Use fake patterns such as `AKIAIOSFODNN7EXAMPLE` only in a throwaway branch and delete it after the negative test.
- Record negative-test output; a phase is not done because the happy path works.

---

## Phase 0 — Stabilize (about 1 day)

### Task 0.1 — Verify the working tree and HEAD

```bash
cd /home/user/autonomous-digital-factory
git status --porcelain
git rev-parse HEAD
```

Expected: empty status; HEAD `8f0f01ee964d784f699096c4fbb57e9870c96df9` or a later commit recorded in the plan. If dirty, stop; do not run Gate A.

### Task 0.2 — Re-run Gate A at HEAD

```bash
ADF_TEST_DATABASE_URL='postgresql://adf:adf-local-test@localhost:5432/adf' \
ADF_OTEL_FILE="$HOME/.hermes/profiles/coding/cache/scratch/adf-otel-out.json" \
HIPCORTEX_URL='http://127.0.0.1:3030' \
.venv/bin/python scripts/adf_gate_a.py
```

Expected: each step `PASS`, final `GATE-A PASS`, and `evidence/acceptance/gate-a.json` with `commit` = HEAD, `dirty_at_start: false`, `passed: true`. Commit:

```bash
git add evidence/acceptance
git -c user.name="Liew Keong Han" -c user.email=farmountain@gmail.com \
  commit -m "chore(evidence): Gate A PASS at $(git rev-parse --short HEAD)"
```

If Gate A fails, stop the phase and fix the failure with its own TDD task. Do not proceed on a stale pass.

### Task 0.3 — Confirm CI at HEAD

```bash
cmd.exe /c "gh run list -R farmountain/autonomous-digital-factory -L 5 \
  --json databaseId,headSha,status,conclusion"
```

Expected: a completed `success` run whose `headSha` equals `git rev-parse HEAD`. If absent, push nothing new; trigger the existing workflow with an empty commit only if the owner approves, or record the gap and wait for the next commit.

### Task 0.4 — Verify PILOT-004 evidence

```bash
.venv/bin/python scripts/adf_pilot.py --verify-evidence \
  --evidence evidence/pilot/PILOT-004.json
```

Expected:

```json
{"decision_accept": true, "approval_binding": true, "artifact_hashes": true,
 "scope_ok": true, "cost_ok": true, "tdd_red_observed": true,
 "review_ok": true, "artifact_commit": true, "evidence_consistent": true}
```

Exit code 0. If any value is false, stop and diagnose before merging PR #2.

### Task 0.5 — Resolve PR #2 and tag PILOT-004

1. Attach the verify output as a PR comment:

```bash
cmd.exe /c "gh pr comment 2 -R farmountain/autonomous-digital-factory \
  --body-file C:\\Users\\Public\\pilot-004-verify.txt"
```

Put the exact JSON output in that file first. If the autonomy policy is recorded at L3/L4 and the evidence verifies, the controller merges; no per-PR human click is required:

```bash
cmd.exe /c "gh pr merge 2 -R farmountain/autonomous-digital-factory --merge \
  --subject 'merge(pilot-004): evidence eea77e9, policy-authorized'"
```

Then:

```bash
git fetch origin
git tag -a pilot/PILOT-004-passed eea77e9 -m "PILOT-004 passed with red exit 2"
git push origin pilot/PILOT-004-passed
```

Expected: PR state `MERGED`; tag exists. Record the policy authorization (level, policy digest, approver of the policy, CI run) in `evidence/pilot/PILOT-004-promotion.json`. Do not call it human review.

### Task 0.6 — Record all decisions

Create `docs/planning/DECISIONS.md` with the table above, the chosen value, date, policy digest and a link to the owner message. Commit `docs(planning): record production decisions`. Do not start Phase 1 until D1 and D2 are filled; D8 is a Phase 4 production-policy decision, not a per-task approval.

### Task 0.7 — Budget ledger test (E1)

Create `tests/plan/test_pilot_ledger.py`:

```python
from pathlib import Path
import pytest
from adf.pilot.ledger import BudgetExceeded, BudgetLedger, BudgetLimits


def test_preflight_allows_under_cumulative(tmp_path: Path):
    ledger = BudgetLedger(tmp_path / "ledger.jsonl")
    ledger.append("P", 1, 0.5)
    ledger.preflight("P", BudgetLimits(per_attempt=1.0, cumulative=2.0, attempts=3), 0.5)
    assert ledger.spent("P") == 0.5


def test_preflight_refuses_cumulative_overflow(tmp_path: Path):
    ledger = BudgetLedger(tmp_path / "ledger.jsonl")
    ledger.append("P", 1, 1.5)
    with pytest.raises(BudgetExceeded, match="cumulative"):
        ledger.preflight("P", BudgetLimits(1.0, 2.0, 3), 0.6)


def test_preflight_refuses_attempt_overflow(tmp_path: Path):
    ledger = BudgetLedger(tmp_path / "ledger.jsonl")
    for attempt in range(3):
        ledger.append("P", attempt + 1, 0.1)
    with pytest.raises(BudgetExceeded, match="attempt"):
        ledger.preflight("P", BudgetLimits(1.0, 2.0, 3), 0.1)


def test_tamper_is_detected(tmp_path: Path):
    path = tmp_path / "ledger.jsonl"
    ledger = BudgetLedger(path)
    ledger.append("P", 1, 0.2)
    path.write_text(path.read_text().replace("0.2", "0.1"))
    assert ledger.verify() is False
```

Run:

```bash
.venv/bin/python -m pytest -q tests/plan/test_pilot_ledger.py
```

Expected: `ModuleNotFoundError` / import failure — the red state.

### Task 0.8 — Implement the ledger

Create `src/adf/pilot/__init__.py` (empty) and `src/adf/pilot/ledger.py`:

```python
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


class BudgetExceeded(RuntimeError):
    pass


@dataclass(frozen=True)
class BudgetLimits:
    per_attempt: float
    cumulative: float
    attempts: int


class BudgetLedger:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def _entries(self) -> list[dict]:
        if not self.path.is_file():
            return []
        return [json.loads(line) for line in self.path.read_text().splitlines() if line]

    def _last_hash(self) -> str:
        entries = self._entries()
        return entries[-1]["hash"] if entries else ""

    def spent(self, pilot_id: str) -> float:
        return sum(
            float(e["payload"]["cost_usd"])
            for e in self._entries()
            if e["payload"]["pilot_id"] == pilot_id
        )

    def attempts(self, pilot_id: str) -> int:
        return sum(
            1 for e in self._entries() if e["payload"]["pilot_id"] == pilot_id
        )

    def append(self, pilot_id: str, attempt: int, cost_usd: float, note: str = "") -> None:
        payload = {
            "pilot_id": pilot_id,
            "attempt": attempt,
            "cost_usd": cost_usd,
            "note": note,
        }
        prev = self._last_hash()
        body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256((prev + body).encode()).hexdigest()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"payload": payload, "prev": prev, "hash": digest}) + "\n")

    def verify(self) -> bool:
        prev = ""
        for entry in self._entries():
            body = json.dumps(entry["payload"], sort_keys=True, separators=(",", ":"))
            expected = hashlib.sha256((prev + body).encode()).hexdigest()
            if entry.get("prev") != prev or entry.get("hash") != expected:
                return False
            prev = entry["hash"]
        return True

    def preflight(self, pilot_id: str, limits: BudgetLimits, next_cap: float) -> None:
        if next_cap > limits.per_attempt:
            raise BudgetExceeded("per-attempt cap exceeded")
        if self.attempts(pilot_id) >= limits.attempts:
            raise BudgetExceeded("attempt cap exceeded")
        if self.spent(pilot_id) + next_cap > limits.cumulative:
            raise BudgetExceeded("cumulative cap exceeded")
```

Run the tests; expected 4 passed. Commit:

```bash
ruff check src/adf/pilot tests/plan/test_pilot_ledger.py
ruff format --check src/adf/pilot tests/plan/test_pilot_ledger.py
git add src/adf/pilot tests/plan/test_pilot_ledger.py
git commit -m "feat(pilot): append-only budget ledger with preflight limits"
```

### Task 0.9 — Wire the ledger into the pilot preflight

In `scripts/adf_pilot.py`, before `execution.run(...)`, add:

```python
from adf.pilot.ledger import BudgetExceeded, BudgetLedger, BudgetLimits

ledger = BudgetLedger(ROOT / "evidence" / "pilot" / "ledger.jsonl")
limits = BudgetLimits(
    per_attempt=cost_cap,
    cumulative=float(budget.get("cumulative_cost_cap_usd", cost_cap * 2)),
    attempts=int(budget.get("max_attempts", 3)),
)
try:
    ledger.preflight(str(spec["id"]), limits, cost_cap)
except BudgetExceeded as error:
    raise SystemExit(f"pilot budget refused: {error}")
```

Add `cumulative_cost_cap_usd` and `max_attempts` to `pilot/tasks/PILOT-004.yaml` (defaults 0.5/3), and a unit test that a second run over the cumulative cap exits non-zero. Run the pilot tests; expected pass. Commit `feat(pilot): enforce cumulative budget preflight`.

### Task 0.10 — Retry policy

Modify `scripts/adf_pilot.py` so a transport `SessionError` may retry once only, and never after `error_max_budget_usd`. Add a test with a fake client that raises twice and asserts one retry. If diagnosis is needed after the second failure, stop; do not spend again. Commit `fix(pilot): one retry per transport class, none after budget exhaustion`.

Phase 0 exit:

- Gate A at HEAD, exit 0, evidence committed.
- CI at HEAD green.
- PR #2 merged, tag exists, promotion record includes the policy authorization.
- Decisions recorded.
- Ledger tests and retry test pass.

---

## Phase 1 — Governance (about 1 day; needs D1, D2, D8)

### Task 1.1 — Confirm ruleset capability

```bash
cmd.exe /c "gh api repos/farmountain/autonomous-digital-factory/rulesets"
```

Expected today: 403 with “Upgrade to GitHub Pro or make this repository public”. Record the output. If D1 = Pro/Team, complete the upgrade in the GitHub UI; repeat until HTTP 200 with `[]`.

### Task 1.2 — Create the main ruleset

Create `ops/github/main-ruleset.json`:

```json
{
  "name": "main-protection",
  "target": "branch",
  "enforcement": "active",
  "conditions": {
    "ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}
  },
  "rules": [
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 0,
        "dismiss_stale_reviews_on_push": true,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": true
      }
    },
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "required_status_checks": [{"context": "test"}]
      }
    },
    {"type": "non_fast_forward"},
    {"type": "deletion"}
  ]
}
```

Use `required_approving_review_count: 1` only if the owner deliberately chooses L1/L2; for L3, keep zero and rely on required checks plus the controller's evidence gates. `require_code_owner_review` stays false for L3 because CODEOWNERS would reintroduce a per-task human click. Apply:

```bash
cmd.exe /c "gh api --method POST repos/farmountain/autonomous-digital-factory/rulesets \
  --input ops/github/main-ruleset.json"
```

Expected: JSON with `"enforcement":"active"` and an id. Then confirm:

```bash
cmd.exe /c "gh api repos/farmountain/autonomous-digital-factory/rulesets"
```

### Task 1.3 — Negative test: direct push rejected

From a clean clone on a throwaway branch:

```bash
git clone https://github.com/farmountain/autonomous-digital-factory.git /tmp/adf-rule-check
cd /tmp/adf-rule-check
git checkout main
git commit --allow-empty -m "rule probe"
git push origin HEAD:main
```

Expected: rejected by the ruleset. Save the exact stderr in `evidence/governance/direct-push-denied.txt`. Delete `/tmp/adf-rule-check`; do not keep the empty commit.

### Task 1.4 — CODEOWNERS and protected paths

Create `.github/CODEOWNERS`:

```
/.claude/                    @farmountain
/.github/                    @farmountain
/scripts/adf_pilot.py        @farmountain
/scripts/adf_gate_a.py       @farmountain
/scripts/guard_command.py    @farmountain
/scripts/protect_paths.py    @farmountain
/scripts/tdd_gate.py         @farmountain
/evidence/                   @farmountain
/docs/evidence/              @farmountain
/src/adf/cec/                @farmountain
/src/adf/api/                @farmountain
/src/adf/connectors/         @farmountain
/src/adf/review/             @farmountain
```

Commit `chore(governance): add CODEOWNERS for protected paths`.

### Task 1.5 — License and security files

Create `LICENSE` from the owner’s D2 choice, `SECURITY.md` with a private reporting address and a 72-hour acknowledgement, `CONTRIBUTING.md` with the evidence/PR checklist, and `CHANGELOG.md` with an `Unreleased` section. Do not choose a license without D2. Commit `docs(governance): add license, security and contribution policy`.

### Task 1.6 — Dependabot

Create `.github/dependabot.yml`:

```yaml
version: 2
updates:
  - package-ecosystem: pip
    directory: /
    schedule: {interval: weekly}
    groups:
      python:
        patterns: ["*"]
  - package-ecosystem: github-actions
    directory: /
    schedule: {interval: weekly}
    groups:
      actions:
        patterns: ["*"]
  - package-ecosystem: docker
    directory: /docker
    schedule: {interval: weekly}
```

After merge, confirm Dependabot ran:

```bash
cmd.exe /c "gh api repos/farmountain/autonomous-digital-factory/dependabot/alerts"
```

Expected: `200` with `[]` or a list, not `404`.

### Task 1.7 — Gitleaks config and CI job

Create `.gitleaks.toml`:

```toml
[extend]
useDefault = true
```

Add to `.github/workflows/ci.yml` a job:

```yaml
  secret-scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: gitleaks
        uses: gitleaks/gitleaks-action@v2
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

Run a local scan first if the binary is available:

```bash
gitleaks detect --source . --redact --no-banner
```

Expected: no leaks. Negative test: create a throwaway branch, add a fake `AKIAIOSFODNN7EXAMPLE`, push, confirm the job fails, delete the branch. Never use a real key.

### Task 1.8 — Actions hardening

In every workflow:
- add `permissions: {contents: read}` at the top;
- set `persist-credentials: false` on checkout;
- replace every `uses: owner/action@vN` with a full commit SHA and a comment naming the tag;
- prohibit `pull_request_target`;
- remove the CI PostgreSQL password literal; generate an ephemeral password per job and pass it via `env`.

Resolve a SHA with:

```bash
cmd.exe /c "gh api repos/actions/checkout/git/ref/tags/v4.2.2 --jq .object.sha"
```

Substitute the returned SHA. Add a policy test script `scripts/check_action_pins.py` that fails if any `uses:` line ends in `@v` or `@main`; run it in CI. Expected on the fixed tree: exit 0; on a planted `@v4`: exit 1.

### Task 1.9 — Environment protection or documented fallback

Try:

```bash
cmd.exe /c "gh api repos/farmountain/autonomous-digital-factory/environments"
```

If the plan supports environment protection, create `production` with required reviewers and environment-scoped secrets. If it does not, create `.github/workflows/deploy.yml` that runs only on `workflow_dispatch` and a tag matching `v*`, with a job-level actor allow-list step:

```bash
test "$GITHUB_ACTOR" = "farmountain"
```

Record the weaker control in `docs/production-readiness/governance.md`. Never put a production secret in a repository secret when environment protection is unavailable; use BWS at runtime.

Phase 1 exit: ruleset active; direct push rejected; failing-test PR blocked; planted secret fails; unpinned action fails; Dependabot ran; Gate A or its fast subset is a required check (add `gate-a` job after Phase 0 if runtime permits).

---

## Phase 2 — Deployable unit and supply chain (4 to 5 days)

### Task 2A.1 — ADR-DEPLOY-001

Create `docs/adr/ADR-DEPLOY-001-runtime-unit.md` with:
- processes: `adf-api`, `adf-worker`, `adf-scheduler`, `adf-verify` job;
- entrypoints and ports;
- config contract (environment names, secret handles, no raw secrets);
- migration tool and expand/contract rules;
- `/healthz` (no dependencies) and `/readyz` (DB reachable, schema at head);
- blue/green and rollback semantics;
- data retention and evidence storage.
Commit `docs(adr): define deployable runtime unit`. No code starts until this is merged.

### Task 2B.1 — Add API dependencies and a failing health test

Add to `pyproject.toml` dependencies: `fastapi>=0.115,<1`, `uvicorn[standard]>=0.34,<1`; dev dependencies: `httpx>=0.28,<1`, `alembic>=1.14,<2`, `pyjwt[crypto]>=2.10,<3`.

Create `tests/plan/test_api_health.py`:

```python
from fastapi.testclient import TestClient
from adf.api.app import create_app


def test_healthz_is_independent_of_db():
    client = TestClient(create_app(db_ready=lambda: False))
    assert client.get("/healthz").status_code == 200


def test_readyz_is_503_when_db_down():
    client = TestClient(create_app(db_ready=lambda: False))
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["ready"] is False


def test_readyz_is_200_when_db_up():
    client = TestClient(create_app(db_ready=lambda: True))
    assert client.get("/readyz").status_code == 200
```

Run: `.venv/bin/python -m pytest -q tests/plan/test_api_health.py`; expected import failure.

### Task 2B.2 — Implement the API skeleton

Create `src/adf/api/__init__.py` (empty) and `src/adf/api/app.py`:

```python
from __future__ import annotations

from collections.abc import Callable

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from adf.reliability.health import HealthRegistry, HealthStatus


def create_app(*, db_ready: Callable[[], bool]) -> FastAPI:
    app = FastAPI(title="ADF", version="0.1.0")
    registry = HealthRegistry()
    registry.register("database", critical=True)

    @app.get("/healthz")
    def healthz() -> dict:
        return {"live": True}

    @app.get("/readyz")
    def readyz() -> JSONResponse:
        registry.record(
            "database", HealthStatus.HEALTHY if db_ready() else HealthStatus.UNAVAILABLE
        )
        payload = registry.snapshot()
        return JSONResponse(payload, status_code=200 if payload["ready"] else 503)

    return app


def _db_ready() -> bool:
    # Wired in Task 2B.4; returns False until then so readiness fails closed.
    return False


app = create_app(db_ready=_db_ready)
```

Run the test: expected 3 passed. Commit `feat(api): health and readiness probes`.

### Task 2B.3 — Migration baseline

```bash
.venv/bin/alembic init migrations
```

Configure `migrations/env.py` to read `ADF_DATABASE_URL` and target `adf` metadata. Create `migrations/versions/0001_tenant_rls.py` with the exact SQL from `docker/postgres/001_tenant_rls.sql` inside `op.execute(...)`. Then:

```bash
ADF_DATABASE_URL="$ADF_TEST_DATABASE_URL" .venv/bin/alembic upgrade head
ADF_DATABASE_URL="$ADF_TEST_DATABASE_URL" .venv/bin/alembic downgrade base
ADF_DATABASE_URL="$ADF_TEST_DATABASE_URL" .venv/bin/alembic upgrade head
```

Expected: upgrade, downgrade, upgrade all exit 0; rerun upgrade is a no-op. Add `tests/plan/test_migrations.py` using a scratch schema or database. Commit `feat(db): versioned tenant/RLS migration baseline`.

### Task 2B.4 — Wire DB readiness and startup role check

In `src/adf/api/app.py`, replace `_db_ready` with a psycopg connection check:

```python
def _db_ready() -> bool:
    import os
    import psycopg

    try:
        with psycopg.connect(os.environ["ADF_DATABASE_URL"], connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return True
    except Exception:
        return False
```

At startup, assert the application role is not superuser, not table owner and has no `BYPASSRLS`; raise on failure. Add tests using a fake connection or the live test DB. Commit `feat(api): fail-closed DB readiness and role assertion`.

### Task 2C.1 — Production image

Create `docker/Dockerfile.prod`:

```dockerfile
FROM python:3.12-slim AS builder
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /build
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install .

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 worker
COPY --from=builder /install /usr/local
WORKDIR /app
USER 10001
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=2s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=1)"
CMD ["uvicorn", "adf.api.app:app", "--host", "0.0.0.0", "--port", "8080"]
```

Build and test:

```bash
docker build -f docker/Dockerfile.prod -t adf-api:test .
docker run --rm --read-only --cap-drop=ALL --security-opt no-new-privileges \
  -p 18080:8080 adf-api:test
curl -fsS http://127.0.0.1:18080/healthz
```

Expected: `{"live":true}`; readiness 503 without DB. Add `tests/plan/test_image.py` or a shell test that asserts the image does not contain `pytest` or `ruff`:

```bash
docker run --rm adf-api:test python -c "import importlib.util,sys; sys.exit(0 if importlib.util.find_spec('pytest') is None else 1)"
```

Commit `feat(container): production API image`.

### Task 2D.1 — CI security job (advisory first)

Add `.github/workflows/security.yml` with jobs for `pip-audit`, `bandit -r src`, `semgrep --config p/ci`, `gitleaks`, and Trivy on the built image. Run advisory (`continue-on-error: true`) for one week, record findings, then make critical/high blocking. Pin actions by SHA. Add `docs/security/SCAN-WAIVERS.md` for every waiver with owner and expiry. Commit `ci(security): advisory supply-chain scans`.

### Task 2E.1 — Release workflow

Create `.github/workflows/release.yml` on `push: tags: ["v*"]`:
- build `docker/Dockerfile.prod`;
- push to `ghcr.io/farmountain/autonomous-digital-factory` by digest;
- generate CycloneDX SBOM;
- `cosign sign` keyless with GitHub OIDC;
- attest provenance;
- create a GitHub release with changelog and image digest.

Verify:

```bash
cosign verify ghcr.io/farmountain/autonomous-digital-factory@sha256:<digest> \
  --certificate-identity-regexp 'https://github.com/farmountain/autonomous-digital-factory/.github/workflows/release.yml@refs/tags/v.*' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Expected: verification succeeds for the release image; fails for a branch/fork image. Cut `v0.1.0-rc1` when the release policy is satisfied; no per-release human click unless the policy says so.

Phase 2 exit: ADR merged; API/worker entrypoints named; health behavior proven; migrations round-trip; production image non-root/read-only; scans, SBOM and signature verified; release tag exists.

---

## Track E — Evidence and pilot governance

- E1 ledger: Phase 0 tasks 0.7-0.9.
- E2 retry cap: Phase 0 task 0.10.
- E3 payload fixtures: add `tests/fixtures/claude_bash_failure.json` containing the exact PostToolUseFailure payload (`error: "Exit code 2"`). Add a replay test that feeds it to `record_tool_event.py` and asserts `exit_code: 2`; add a CLI version drift check against `claude --version` and the fixture's `version`. Commit `test(harness): replay failed-Bash payload fixtures`.
- E4 signing (D9): generate an SSH signing key outside the agent; configure `gpg.format ssh`, sign commits and evidence JSON, publish `.github/allowed-signers`, and extend `verify-evidence` to fail unsigned evidence when `ADF_REQUIRE_SIGNED_EVIDENCE=1`. Never place the key in the repo or environment of an agent session.
- E5 production policy: record PR #2's policy authorization (level, policy digest, CI run) in `evidence/pilot/PILOT-004-promotion.json`; do not call it human review.
- E6 hook scoping: add `ADF_PILOT_ID`; hooks run only when it matches a spec in `pilot/tasks/`; a test starts a second session without it and asserts hooks are inert. Do not let the agent unset it.
- E7 DLP: add `gitleaks detect --staged` to the pilot precommit path; keep the guard documentation explicit that it is command policy, not DLP.

Exit: cumulative cap refuses; fixture replay reproduces the historical failures on pre-fix commits and passes on current; unsigned evidence fails when required; hooks inert without the pilot ID.

---

## Track R — Optional review providers

### Task R1.1 — Interface test

Create `tests/plan/test_review_provider.py`:

```python
from adf.review.base import DisabledProvider, ReviewResult


def test_disabled_provider_is_skipped_not_passed():
    result = DisabledProvider().review("diff", {})
    assert isinstance(result, ReviewResult)
    assert result.status == "SKIPPED"
    assert result.verdict == "NOT_RUN"
```

Run; expected import failure.

### Task R1.2 — Implement the interface

Create `src/adf/review/__init__.py`, `src/adf/review/base.py`:

```python
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class ReviewFinding:
    severity: str  # S1..S4
    summary: str
    path: str | None = None
    line: int | None = None


@dataclass
class ReviewResult:
    provider: str
    status: str  # OK | SKIPPED | ERROR
    verdict: str  # ACCEPT | REJECT | NOT_RUN
    findings: list[ReviewFinding] = field(default_factory=list)
    raw_digest: str = ""
    cost_usd: float | None = None
    error: str | None = None


class ReviewProvider(Protocol):
    name: str

    def review(self, diff: str, context: dict) -> ReviewResult: ...


class DisabledProvider:
    name = "disabled"

    def review(self, diff: str, context: dict) -> ReviewResult:
        return ReviewResult(self.name, "SKIPPED", "NOT_RUN")
```

Implement `LocalProvider` by wrapping the existing sonnet call. Tests pass; commit `feat(review): provider interface with disabled default`.

### Task R2.1 — CodeRabbit CLI adapter

Create `src/adf/review/coderabbit.py` with:
- `subprocess.run(["coderabbit", "review", "--uncommitted", "--agent"], timeout=...)`;
- missing binary -> `ERROR`, not pass;
- non-zero -> `ERROR`;
- parse JSON only; malformed -> `ERROR`;
- normalize `severity` to S1-S4 and write artifact.
Add tests with a fake executable script in `tmp_path` for success, malformed, timeout, non-zero and missing binary. Do not call the real service in unit tests. Commit `feat(review): optional coderabbit CLI adapter`.

### Task R3.1 — Egress gate

Add `allow_third_party_review` to `config/review/providers.yaml`, default false. The adapter refuses when false. Log `{provider, diff_digest, bytes, tenant}` to `evidence/review/egress.jsonl` only when enabled. Add a test that default config never calls `subprocess`. Commit `feat(review): explicit egress consent for third-party review`.

### Task R4.1 — Calibration

Run the CLI on 10 already-merged PRs beside the local reviewer; a human adjudicates. Buy criteria: at least half of S1/S2 findings actionable and at least two true defects the local reviewer missed. Record in `docs/planning/CODERABBIT-CALIBRATION.md`. No paid app until this passes.

---

## Phase 3 — Runtime to staging (8-10 days plus a 7-day window; needs D7)

Staging must be Tier 1: an owner-approved VM or cluster with a spend cap. Tier 0 proves logic only.

### Task 3.1 — OIDC conformance tests

Add `tests/plan/test_oidc.py` using a generated RSA key and JWKS: valid token, expired, wrong issuer, wrong audience, `alg=none`, unknown key, tenant claim mapping. Implement `src/adf/api/auth.py` with PyJWT and JWKS caching. The tenant comes only from a verified claim. Expected: all negative cases 401; valid case 200. Commit `feat(auth): OIDC verification with tenant claim`.

### Task 3.2 — Tenant isolation on the deployed service

Create a dedicated `adf_app` role that is not owner/superuser and has no BYPASSRLS. At startup assert:

```sql
SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user;
```

Expected: both false. Add cross-tenant tests through every endpoint class generated from the OpenAPI schema, plus the raw SQL path and concurrent connection-pool leakage. Commit `test(tenants): live RLS and pool isolation`.

### Task 3.3 — Staging blue/green

Create `compose.staging.yaml` with two app stacks (`blue`, `green`), a reverse proxy, one managed PostgreSQL, and a migration job. Scripts:
- `scripts/staging_deploy.sh <image-digest>` starts the idle color, waits for `/readyz`, flips traffic, records the previous digest;
- `scripts/staging_rollback.sh` flips back and records the evidence.
Inject a bad release (failing readiness) and verify automatic rollback. Evidence `evidence/staging/canary-rollback.json`.

### Task 3.4 — Backup and restore drill

Script `scripts/backup_restore_drill.sh`:
- dump the database encrypted;
- restore into a clean instance;
- compare row counts and checksums;
- write `evidence/staging/restore-<date>.json` with RPO/RTO.

Run twice; the second run is performed by another person using only the runbook.

### Task 3.5 — OTel and SLO window

Configure `config/observability/otel-collector.yaml` and the API/worker exporters. Define SLIs: API success ratio, p95 latency by endpoint class, job completion within deadline, readiness. Run synthetic traffic for 7 consecutive days; store `evidence/staging/slo-<window>.json`. Do not compress the window.

### Task 3.6 — Secrets

Inject BWS/secret-manager handles at runtime; no secret in the image, compose file, logs or evidence. Add a 24-hour log sample scan and an image-layer scan. Evidence `evidence/staging/secret-scan.json`.

Phase 3 exit: `/healthz`/`/readyz` correct with DB stopped; OIDC/isolation suites pass against the deployed URL; canary and rollback evidence; two restore drills; 7-day SLO report; secret scans clean.

---

## Track C — Connectors

### Task C0.1 — SPI and registry tests

Create `tests/plan/test_connectors.py`:

```python
import pytest
from adf.connectors.base import Capability, ConnectorError, ConnectorRegistry


class Fake:
    id = "fake"
    version = "1.0"
    capabilities = frozenset({Capability.OBJECT_STORE})

    def validate(self, config, credentials): return []
    def plan(self, intent): return {"id": "p"}
    def apply(self, plan, approval): return {"ok": True}
    def observe(self, resource_id): return {"ok": True}
    def destroy(self, resource_id, consent): return {"ok": True}


def test_unknown_plugin_fails_closed():
    registry = ConnectorRegistry()
    with pytest.raises(ConnectorError):
        registry.get("missing")


def test_duplicate_id_fails_closed():
    registry = ConnectorRegistry()
    registry.register(Fake())
    with pytest.raises(ConnectorError):
        registry.register(Fake())
```

Run; expected import failure.

### Task C0.2 — Implement the SPI

Create `src/adf/connectors/base.py`:

```python
from __future__ import annotations

from enum import StrEnum
from typing import Protocol


class Capability(StrEnum):
    OBJECT_STORE = "object_store"
    IDENTITY = "identity"
    SECRET_MANAGER = "secret_manager"
    KMS = "kms"
    AUDIT_SINK = "audit_sink"
    AI_INFERENCE = "ai_inference"
    VECTOR_STORE = "vector_store"
    QUEUE = "queue"
    NOSQL = "nosql"


class ConnectorError(RuntimeError):
    pass


class Connector(Protocol):
    id: str
    version: str
    capabilities: frozenset[Capability]

    def validate(self, config: dict, credentials): ...
    def plan(self, intent: dict) -> dict: ...
    def apply(self, plan: dict, approval): ...
    def observe(self, resource_id: str) -> dict: ...
    def destroy(self, resource_id: str, consent): ...


class ConnectorRegistry:
    def __init__(self) -> None:
        self._items: dict[str, Connector] = {}

    def register(self, connector: Connector) -> None:
        if connector.id in self._items:
            raise ConnectorError(f"duplicate connector: {connector.id}")
        self._items[connector.id] = connector

    def get(self, connector_id: str) -> Connector:
        try:
            return self._items[connector_id]
        except KeyError as error:
            raise ConnectorError(f"unknown connector: {connector_id}") from error
```

Run tests; 2 passed. Commit `feat(connectors): fail-closed SPI and registry`.

### Task C0.3 — Entry-point loading and trust tiers

Implement `src/adf/connectors/registry.py` using `importlib.metadata.entry_points(group="adf.connectors")`, an allowlist file `config/connectors/allowlist.yaml`, and a hash check against the installed distribution files. T1 first-party in-process; T2 out-of-process (subprocess or Unix-socket sidecar) with scrubbed env, no inherited credentials, egress allowlist and resource limits. Tests: unknown, broken and unsigned plugin fail closed; T2 has no broker secret in env.

### Task C1.1 — BytePlus connector

Wrap the existing `src/adf/integration/adapters` and B-EXT-1 behavior: TOS object store, IAM identity, KMS, audit sink. Start read-mostly; one controlled write with an executed destroy under D7. Record `evidence/connectors/byteplus-smoke.json`. No other provider is on the critical path.

C2-C8 (AWS, GCP, Azure, Alibaba, Tencent, Firebase, AI providers) start only after D4 and Phase 3 exit; each needs the C0 conformance suite and a live smoke with credentials. Do not add their SDKs to the base install.

---

## Phase 4 — Certification (5-10 days plus lead time)

1. STRIDE threat model covering API, worker, hooks, evidence, connectors and supply chain. Each threat maps to a test or an owner-accepted risk.
2. Independent pentest or time-boxed internal red team. No open S1/S2 at exit.
3. DR drill: node/region loss; measured RTO against declared RTO.
4. On-call: rotation, runbooks, alert-to-runbook mapping, one game day.
5. Audit anchor: anchor evidence-chain digests to Sigstore Rekor or RFC 3161; verifier detects tampering and history rewrite.
6. `assessment-v3.json` generated by `scripts/assess_production.py` from linked evidence. A hand-edited `approved_for_production: true` must fail verification. Retire stale reasons only with evidence links.
7. Production authorization is a policy decision recorded once under D8: for L3 the controller evaluates the evidence against the policy; for L4 the owner pre-authorizes the release envelope. Until then `production_approval` remains false. Do not require a human click per release.

Exit: every assessment criterion links to an evidence artifact; independent review completed; the production policy decision is recorded and machine-verifiable.

---

## Tests and validation

Per code task:

```bash
.venv/bin/python -m pytest -q <new test>
ruff check src tests scripts
ruff format --check src tests scripts
```

Expected: the first run fails for the right reason; after implementation, all pass; no warnings that indicate skips. Negative tests are mandatory: direct push rejected, failing PR blocked, planted secret fails, unpinned action fails, readiness 503 with DB down, cross-tenant read denied, unknown connector fails, unsigned evidence fails.

Before each phase gate:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python scripts/adf_gate_a.py
git status --short
```

Expected: full suite passes; Gate A PASS; clean tree.

## Risks, tradeoffs and open questions

1. Stale evidence is the top risk. Phase 0 exists to prevent a false "HEAD passes" claim.
2. Governance is unenforced today. A private repo on a plan without rulesets cannot require checks; the Phase 1 fallback is weaker and must be documented.
3. The deployable unit and migrations do not exist. Phase 2 is a product decision, not packaging.
4. RLS bypass: a table owner, superuser or BYPASSRLS role makes isolation tests pass for the wrong reason. Assert the role at startup and in CI.
5. Plugin trust: signing proves origin, not behavior. T2 connectors must be out-of-process with broker credentials and egress limits.
6. Cost: the pilot already ran about 3.5x the approved cap. The ledger and attempt cap are not optional.
7. Harness drift: the last three failures were payload-format mismatches with Claude Code. Fixtures and a CLI version pin are required.
8. Secret exposure: evidence, prompts and hook logs are committed. Run full-history gitleaks before any visibility change.
9. Self-approval and unsigned evidence are real today. A solo owner cannot satisfy a one-approver rule; record the limitation.
10. Global hooks constrain unrelated sessions. Scope them to a pilot ID.
11. Tier 1 staging and cloud credentials are not authorized. Without D7, Phase 3 cannot certify.
12. CodeRabbit prices and model family are not pinned. Re-check pricing; never call it an independent verifier.

## Sequencing summary

Decision D1/D2/D8 -> Phase 0 -> Phase 1 -> ADR-DEPLOY-001 -> API skeleton and migrations -> production image and supply chain -> Track E -> Track R -> Phase 3 (needs D7) -> Phase 4 -> assessment-v3. Track C0 starts after the Phase 2 skeleton; C1 BytePlus is the only provider on the critical path. Kubernetes is a later packaging change unless D3 flips.
