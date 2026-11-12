# Week 6 · S13-R2 — Independent AI re-review verdict (Claude)

Status: S13-R2 G9 evidence · READ-ONLY · reviewer: Claude (Anthropic, authenticated
claude.ai session), distinct from implementer and acceptance-criteria author; is
audit/blob identity. Artifacts are bound by the commit SHA and the SHA-256 values in
s13-r2-report.md.

## Overall verdict

NO-GO (narrow). The remediation improved the design, but evidence produced before
these fixes could not be defended. Small diffs remain, not a redesign. Five blocking
items are listed; with them landed and hashes confirmed, Claude expects
GO-WITH-CONDITIONS subject to human sign-off.

## Finding-by-finding

- B3 (store): MUST go further — the (tail_anchor,count) pin is not genuinely
  external or required (no checkpoint exporter, no read from a committed git
  object); PENDING is never read by verify (no dangling-PENDING detection; a crash
  permanently blocks the run_id); run_id check is a substring match ("run-1" vs
  "run-10"); orphans() reads the manifest before its exists() guard (raises on
  missing manifest); meta file and directory not fsynced; no writer lock; malformed
  manifest line raises instead of returning False; run_id unsanitized.
- M6 (cost): PARTIALLY RESOLVED (provisional, not refuted) — four published figures
  mutually consistent (baseline share 0.4297, candidate 0.5703 → candidate +1.36%
  per arm; billing stays unreconciled). Residuals: no test asserts the pooled
  values; plan-length weighting confound remains; valid flags are S12's unless
  re-derived under the R2 rubric; record_billing overwrites the arithmetic-note;
  v2 re-run overwrites.
- M7/B1 (prereg): PARTIALLY RESOLVED — schema checks key presence only (empty
  strings/None/{}. pass); schema_version never checked at readiness; lineage is
  optional and not re-verified (an altered v1 goes undetected); the anchor is
  regenerated from whatever prereg is handed and written to the working tree, so
  it is NOT independent — independence requires reading the anchor from a
  human-committed git object; frozen_at is self-reported, not evidence of
  freeze-before-first-call; nothing forces the runner to call assert_prereg_ready.
- M8 (claims): PARTIALLY RESOLVED (closest to done) — statement is free text never
  checked ("descriptive_counts with 'candidate is better' passes"); numerator not
  validated (negative or 7/3 passes); NaN denominator passes `<= 0`; artifact_sha256,
  evidence_class, axis, arm and spec_digest unvalidated; axis not tied to claim_type;
  resolved_criterion_ids is caller-supplied, not derived from the frozen prereg's
  acceptance_gates; canonical() unused, nothing enforces the checkpoint.

## Blocking items before any live call (verbatim)

1. B3: bind sha256 and meta_hash into verification with a test that edits the raw
   file and the manifest field together.
2. B3: make the pin required (no defaults), add a checkpoint exporter, and read the
   pin from a committed object, with a pin-less call test.
3. B2: use anchored or structured plan detection, block `or any_extracted`, treat an
   empty stop_reason as unknown rather than normal, put stop_reason ahead of "?",
   and add the counterexamples as tests.
4. M7: enforce the freeze boundary (prereg digest bound into raw artifacts —
   prune the caller MUST call assert_prereg_ready).
5. M8: reject unvalidated statement text and numerator/type violations.

Residual (non-blocking): dangling-PENDING and orphan checks inside verify; writer
lock; directory fsync; ledger reproduction run against the real S12 file; valid-flag
provenance; plan-length denominators; lineage re-check at readiness.

Human sign-off remains separately required. S13 execution BLOCKED; candidate
replacement and all authorization-bound statuses NOT AUTHORIZED.
