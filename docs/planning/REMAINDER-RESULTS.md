# Acceptance remainder — results (2026-12-03)

Approved campaign: UNIT-06, AG-03, AG-04, AG-01/29, ENV-03, GATE-09, AG-25,
IND-06, NFR. Cost cap $15.00, recorded before any call in
`evidence/acceptance/ag03-preregistration.json`.

## Result table

| Item | Result | Evidence |
|---|---|---|
| UNIT-06 mutation | **NOT MET** — 517/669 killed (77.3%) against the 80% target | evidence/acceptance/mutation.json |
| AG-03 fresh ADF-50 | **PASS** — effective 50/50, first-pass 44/50 (0.88, Wilson 76.2-94.4%), $3.00 | evidence/claude-code/ag03-adf50.json, ag03-summary.json |
| AG-04 variance | effective 100/100; strict first-attempt 88/100; pass@1 1.00, pass@5 1.00, spread 0; $5.99 | evidence/acceptance/ag04-variance.json |
| AG-01/29 provenance | fields present: commit, dirty, Claude Code 2.1.319, endpoint api.deepseek.com, model, Python | ag04-variance.json (commit cb740b1, dirty true) |
| ENV-03 wire proof | only `api.deepseek.com:443`; model `deepseek-flash`; zero Anthropic tunnels | evidence/acceptance/wire-proxy.jsonl, wire-proof.json |
| GATE-09 | 96 sessions mapped: 61 gated PASS, 35 W1-W5 PRE_GATE (week-level evidence) | evidence/plan/pre_gate.json, docs/planning/GATE-09-MAPPING.md |
| AG-25 raters | 10-plan sample (not 20); agreement 0.90, Cohen's kappa 0.00, structural 10/10 vs semantic 9/10; model raters, not human | evidence/acceptance/ag25-ratings.json |
| IND-06 cross-family | clean diff: sonnet ACCEPT, deterministic PASS; seeded defect: sonnet REJECT with 2 issues | evidence/acceptance/ind06-verifier.json, ind06-seeded.json |
| NFR | verifier p50 410-464ms, p95 444-491ms at 10/100/1000 tasks; chaos 3/3 fail closed; soak 60s only | evidence/acceptance/nfr.json |

## Mutation detail

| Module | Killed / mutants | Score |
|---|---|---|
| matching | 124 / 165 | 75.2% |
| transactions | 33 / 38 | 86.8% |
| saga | 54 / 54 | 100% (after mutation-killer tests) |
| invoice_flow | 117 / 160 | 73.1% |
| audit hash_chain | 50 / 58 | 86.2% |
| constitution | 17 / 17 | 100% (after mutation-killer tests) |
| tenants models | 72 / 119 | 60.5% |
| deployment release | 50 / 58 | 86.2% |

Survivors in constitution and saga were message-only or boundary mutants and were
killed by exact-message and boundary tests. The remaining survivors are
concentrated in tenants/models (field/model mutations) and invoice_flow /
matching (message and branch mutants). They are triaged as S2 open, not claimed
as covered.

## Honest gaps in this run

- AG-03 provenance `commit` is empty: the run used the version before the
  provenance root fix. AG-04 carries `cb740b1` and `dirty=true`, so it is the
  usable provenance record.
- AG-25 used 10 plans because the 20-plan prompt exceeded the 300s call budget;
  kappa is unstable with one rater at 10/10.
- NFR soak is 60s, not 8h; PostgreSQL and collector were probed at a dead port,
  not killed. Full soak and kill tests remain NOT RUN.
- Human raters for AG-25 are not available; two model raters are reported as a
  non-human proxy.

## Cost

AG-03 $3.00 + AG-04 $5.99 + small probes ≈ $9.3, under the $15 cap.
