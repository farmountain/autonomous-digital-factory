# Week 6 · S13-R2 — offline remediation report

Status: OFFLINE. Zero live planner calls. Every changed artifact is bound by the
SHA-256 digest listed. This report is intended as the package for the targeted
read-only Claude re-review (G9) and remains subject to the separate mandatory
human reviewer sign-off.

## Changed artifacts (SHA-256 bound)

- src/adf/governance/rubric.py — eac479f0…8e960
- src/adf/evaluation/hardened_store.py — 4ea1055b…ed1ea
- src/adf/evaluation/prereg_control.py — a6cc196c…91907
- src/adf/governance/claims_reporting.py — c3593123…d4d84
- src/adf/governance/cost_accounting.py — 192e1737…80f7c
- scripts/week6_s13_r2_w5.py — f9fb3b16…9b93
- tests/test_week6_s13_r2.py — 84f06e77…18b65
- evidence/week6/s13/correction-record-v2.json — 276d703b…b791

## Workstreams and gates

R2-W1 — Evaluation validity (B2): src/adf/governance/rubric.py
Evidence-first, arm-blind rubric. Decisions driven by positive plan-block
detection, stop_reason and usage; NEVER by arm/latency/cost (signature test).
- REFUSAL only when NO plan block AND an explicit refusal phrase → a valid plan
  containing "this step cannot start until step 1" is VALID_PLAN (regression test).
- Mid-word truncation (premature stop_reason) → TRUNCATED, never EXTRACTION_FAILURE.
- EXTRACTION_FAILURE requires positively-detected plan block + normal completion.
- Legacy and hardened extraction recorded as separate axes; usage is a required
  input but never flips a label.
G1: adversarial probes (refusal/clarification/truncation/extraction/valid/invalid/
empty/provider/missing) → correct outcomes; no valid-plan refusal false positive.
G2: parser compatibility and planner quality independently measurable (separate
extraction axes; VALID_PLAN depends on validation).

R2-W2 — Evidence integrity (B3): src/adf/evaluation/hardened_store.py
- Write-ahead PENDING record before any bytes; resolution logged.
- Exclusive-create raw write + fsync; atomic manifest append + fsync.
- Canonical metadata hash (incl. seq) chained into each manifest entry.
- verify_chain REQUIRES an externally pinned (tail_anchor, expected_count)
  checkpoint — fail-closed detection of deletion, reordering, truncation, rollback,
  metadata edits, orphans and manifest modification.
Threat model stated: a hash chain cannot stop a whole-chain rewrite; integrity
depends on the independently retained checkpoint (git-committed tail/count).
G3: store attacks (deletion/truncation/rollback/overwrite/replay/orphan/tamper)
detected or prevented.

R2-W3 — Preregistration trust (M7/B1): src/adf/evaluation/prereg_control.py
- freezelineage() enforces required top-level fields and records immutable
  lineage (supersedes_path + supersedes_sha256) to the prior artifact.
- Refuses overwrite.
- assert_prereg_ready() is the freeze-before-first-call execution boundary:
  fails closed on missing external anchor, modified artifact, field-schema
  violation or anchor mismatch.
G4/G5: prereg cannot be used without schema validation, lineage and an independent
anchor; freeze-before-first-call is enforced at the boundary.

R2-W4 — Claim enforcement (M8): src/adf/governance/claims_reporting.py
- Default-deny reporting checkpoint over a STRUCTURED ClaimRecord (whitelisted
  claim type, axis, arm, spec, numerator, denominator including inconclusives,
  evidence class, artifact sha, resolved criterion id).
- Unsupported claim type, missing/zero denominator, or unresolved criterion →
  REJECTED (fatal), not warned.
G7: unsupported claims fail closed at the reporting checkpoint.

R2-W5 — Historical correction: evidence/week6/s13/correction-record-v2.json
- Preserves correction-record.json (v1) and points to it via lineage hash.
- Corrects the pooled figures: baseline $0.010098, candidate $0.007713 (the v1
  values $0.020195/$0.015427 were a one-arm divisor bug).
- Per-arm corrected figures reproduced from the preserved S12 ledger: baseline
  $0.008679, candidate $0.008797 → candidate marginally more expensive.
- arithmetic_reconciled computed from the ledger (per-run sum == arm totals ==
  ledger total); billing_reconciled remains False (provider usage capture not
  implemented).
G6/G8: M6 calculations reproduce from the original ledger; billing status
explicitly separate; correction record arithmetically verified and historically
traceable.

## Gate disposition

G1 PASS · G2 PASS · G3 PASS · G4 PASS · G5 PASS · G6 PASS · G7 PASS · G8 PASS ·
G9 (independent Claude re-review) PENDING · human reviewer sign-off PENDING.

Test evidence: 995 passed host + container, Ruff clean. S13 live execution
remains BLOCKED; candidate replacement and all authorization-bound statuses
NOT AUTHORIZED.
