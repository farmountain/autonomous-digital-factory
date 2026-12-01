# Gap closure — 2026-12-01

Scope: close every gap that can be closed in-repo with real evidence, and state
the remainder as blocked on an external dependency. The parked operational-trust
track (B-EXT-1..5) stays ON HOLD.

Verification environment: PostgreSQL 17 (docker, local), HipCortex 3.18.2
(linux-amd64 release binary, port 3030), opentelemetry-collector-contrib 0.115.0
(file exporter), WSL. Full suite: 1461 passed, 0 skipped, 0 failed.

## Closed with live evidence

| Gap | Evidence | Test |
|---|---|---|
| W6-G9 real HipCortex process | health, ingest, actor-scoped query, provenance against the 3.18.2 binary | tests/plan/test_gap_w6_g9.py |
| W7-G4 memory isolation | records partitioned by verified TenantContext; cross-tenant read is None; missing context denied | tests/plan/test_gap_w7_g4_g5.py |
| W7-G5 evidence isolation | tenant_evidence under FORCE RLS as adf_app | tests/plan/test_gap_w7_g4_g5.py |
| W7-G13 cross-project dependency | cross-project impact, cycle/self rejection, cross-tenant grant required | tests/plan/test_gap_w7_g13.py |
| W7-G14 worker-crash recovery | checkpointed round; resume skips completed; no duplicate ledger events | tests/plan/test_gap_w7_g14.py |
| W10-G16 business evidence graph | transaction -> capability, approval, ERP record, verification, settlement; digest bound | tests/plan/test_gap_w10_g16.py |
| CF-01 checkpoint isolation | tenant_checkpoints under FORCE RLS | tests/plan/test_gap_w7_g4_g5.py |
| CF-02 SBOM + provenance | CycloneDX 1.5 from installed RECORD hashes; artifact sha256 | tests/plan/test_gap_cf02.py |
| CF-02 canary/rollback | two real HTTP processes; healthy candidate promoted; failed candidate rolled back, primary still serving | tests/plan/test_gap_cf02.py |
| CF-03 OTLP export | span POSTed as OTLP/JSON, accepted by otelcol-contrib, present in the file exporter | tests/plan/test_gap_cf03.py |
| CF-04 durable ledger | tenant_usage under RLS; idempotent event ids; per-tenant totals; unreconciled query | tests/plan/test_gap_w7_g4_g5.py |

## Partial

| Item | What is proven | What is missing |
|---|---|---|
| CF-02 deployment | process-level canary and rollback executed | container/orchestrator deployment; rootless docker build fails with `crun: create /sys/fs/cgroup/docker: Permission denied` |
| SLO | real concurrent load measured, p95 and error budget gate enforced | production traffic and a production environment |
| CF-04 reconciliation | durable events, totals, unreconciled set | billing/invoice source to reconcile against |
| W7-G4/G5 scale | service and database boundaries enforced | network-distributed service deployment |

## Blocked on external dependency

| Item | Blocker |
|---|---|
| CF-05 external anchor | no external notary/witness service; self-anchoring is not evidence |
| Production identity | no IdP, OIDC discovery or JWKS endpoint; fixture identities only |
| Production deployment | rootless docker cannot create cgroups; no orchestrator or staging cluster |
| Production SLO | no production environment or traffic |
| External notarisation | same as CF-05 |
| Multi-model reliability | Anthropic sonnet-4-5 proved on 3 ADF-50 tasks; no repeated live runs across providers |
| B-EXT-1..5 | parked by instruction; Bootstrap Apply NOT AUTHORIZED |

## Live agent execution (2026-12-01)

ADF-50 has now been executed through live Claude Code sessions, closing the
"never executed by a live agent" gap. First pass: 46/50 accepted, 4 CLI transport
exits; bounded retry of the 4: 4/4 accepted. Effective 50/50. Cost $2.99.
Anthropic claude-sonnet-4-5 was exercised separately (probe + 3/3 tasks).
Details and session ids: `docs/planning/CLAUDE-CODE-PROOF.md`.
Production certification remains blocked on the external items above.


## Reproduce

    export ADF_TEST_DATABASE_URL='postgresql://adf:<local>@localhost:5432/adf'
    export HIPCORTEX_URL='http://127.0.0.1:3030'
    export ADF_OTEL_FILE=/home/user/.hermes/profiles/coding/cache/scratch/adf-otel-out.json
    .venv/bin/python -m pytest -q
    .venv/bin/python scripts/adf_plan_gate_runner.py --all

Servers used for this run: HipCortex 3.18.2 (release binary), otelcol-contrib
0.115.0 with a file exporter, PostgreSQL 17 in docker.

## Honest status

- 61/61 plan sessions PASS; 1461 tests pass with live dependencies, no skips.
- The eleven items above are no longer claims without evidence.
- Production certification is still NOT achieved. The blockers are external
  infrastructure and independent evidence, not missing modules.
- `deployment_allowed` remains false until the blocked items are closed.
