# Week 6 · S13 — Independent AI adversarial review (Claude)

Status: S13-G8 (AI reviewer) evidence artifact · committee-bound by this file's
commit SHA and the file digest.

## Reviewer and independence disclosure

- Reviewer: Claude (Anthropic model, "Sonnet 5.5 · 超高" per the browser session),
  via the authenticated claude.ai browser session, READ-ONLY.
- Access: read-only inspection of the pasted artifacts only. No code changes, no
  messages on ADF, no approvals, no live planner calls, no account changes.
- Relationship: Claude is an external AI instance distinct from the implementing
  model (deepseek). It did not implement S13 and did not author the S13 acceptance
  criteria. It is NOT the human reviewer; human sign-off remains a separate,
  outstanding gate (S13-G8 human, appointment pending).
- Material reviewed: S12 audit.json, S13 pre-registration.json (v1) and its digest,
  raw_capture.py, raw_vs_normalized.py, preregistration.py, prereq.json (pasted).
- Limits stated by reviewer: did not see the runner, legacy/hardened parsers,
  validator, the two prompts, the five task specs, or any tests; some pasted files
  were truncated/garbled; did not recompute the prereg digest.

## Verdict

NO-GO as submitted (pre-registration digest ce3049e9…). Convertible to
GO-WITH-CONDITIONS after the conditions below. No live calls are authorized. Because
the fixes change both the pre-registration and the code, a targeted re-review of the
delta (not a self-certified pass) is required.

## Findings (verbatim transcript)

### BLOCKERS

B1. The frozen prereg lacks operational definitions and pinned identifiers.
    Not defined: primary metric per axis, the decision table mapping outcome
    patterns to (a)/(b)/(c), denominators, and thresholds. Not pinned: prompt text
    or digests, spec IDs and their selection procedure, model snapshot, temperature
    and max_tokens, parser/validator/harness versions, cost-cap value,
    counterbalancing schedule and seed, and retry policy. "Reviewer approves final
    sample size" is left pending inside an already-frozen document. Objective text
    has a "(b) or (b)" defect and two overlapping gate lists. Fix: supersede with a
    new frozen version that records lineage to v1; do not edit in place.

B2. Axis 1 is not measurable as built, and classify() bakes in an unsupported
    interpretation. RawAssessment only records text-present/length/marker; any
    non-empty text with no extracted plan becomes "INCONCLUSIVE_BY_EXTRACTION",
    hiding refusals, clarifications, truncation and prose-only replies as parser
    issues. The S12 ledger contradicts the root finding: all six S12 INCONCLUSIVE
    runs cost $0.0207–0.0241 and took 2.3–4.4 s, while every VALID run cost ≥ $0.037
    and took ≥ 6.85 s; baseline recovery-1 was valid ($0.0453, 10.39 s) while
    recovery-2/3 were short ($0.0212, 2.65 s / $0.0209, 2.31 s); candidate
    recovery-3 is also inconclusive. That looks like short non-plan output, not a
    full plan in an unparseable format. Fix: use a frozen, arm-blind rubric applied
    to the raw bytes (complete plan / plan in other format / truncated fragment /
    non-plan text / empty); label extraction failure a parser issue only when the
    rubric finds a complete plan.

B3. The raw store is not immutable and can lose run records. Metadata is keyed by
    {digest}.json, so identical raw outputs from different runs collide and the later
    write overwrites the earlier run_id/arm/timestamp; writes use write_bytes/
    write_text (silent overwrite); a self-consistent rewrite of both .raw and .json
    passes verify_artifact, so the digest only catches accidental corruption. Fix:
    key records by run_id, use exclusive create ("xb"), and keep a hash-chained
    append-only manifest anchored in a git commit; add collision, overwrite and
    tamper tests.

### MAJOR

M1. "Exact output" not guaranteed: planner_call()->str already receives processed
    text (newline translation, stripping, first-content-block-only). Missing from
    artifact: prompt digest, full response envelope, stop_reason (to rule out
    max_tokens truncation), usage tokens (needed for G7), request/response IDs,
    returned model ID, start and end times; no prereg_digest field; RawArtifact does
    not match prereg's raw_artifact_fields. Parser/validation results cannot be
    added to a frozen artifact without overwriting — they need a separate append-only
    evidence record keyed to the raw digest.

M2. Failure path does not retain runs: if planner_call or persist_and_verify raises,
    no record is guaranteed; no write-ahead PENDING ledger; SDK-internal retries
    unspecified (would break the 30-call count and could replace a failed output).
    Fix: write a PENDING record before each call, define terminal states (incl.
    API_ERROR, PERSIST_FAILED), forbid retries.

M3. Prompt and construct confounds: the candidate prompt bundles dependency content
    with format/schema/length changes; effect cannot be attributed to dependency
    explicitness unless a format-only control arm is added or claims are restricted
    to the "candidate prompt bundle". Axis 3 can re-entangle format with quality —
    show the validator is schema-neutral across arms. Raw assessor must be blind to
    arm; pre-specify which parser (legacy or hardened) defines the primary outcome.

M4. Design confounds: all 5 specs are provenance (the category that failed 3/3 for
    baseline in S12) — selection on the outcome, with the selection procedure not
    stated; effective n is 5 (reps nested in specs; near-duplicates at temperature 0);
    counterbalancing, temperature and cache state unspecified (prompt-caching differs
    by arm/order and affects cost/latency); S12 vs S13 harnesses differ so S12 must
    not be pooled; consider a both-arms-succeeded control spec from multi_step.

M5. Denominators and stopping unsound: no per-axis denominators (axis 3 computed only
    over extracted plans is conditional on a post-treatment variable); primary
    analysis should be intention-to-treat over all 30 runs with inconclusives as
    their own cell and best/worst bounds; cost cap has no value and candidate costs
    ~2x in S12 provenance so it would hit the cap first and break pairing — stop
    pair-wise/block-wise, treat partial as partial.

M6. Inherited S12 analysis has a denominator bug and the cost "reconciliation" is
    circular: cost_per_accepted_task = pooled total ÷ 2× per-arm accepted tasks
    (1.11074/110 = 0.010098, 1.11074/144 = 0.007713), but the per-arm figures are
    baseline $0.47732/55 = $0.00868 vs candidate $0.63342/72 = $0.00880 — the
    candidate's apparent cost advantage reverses; accepted_tasks sums plan sizes
    (mixes plan length with acceptance); "not worse in any category" is contradicted
    by validation_acceptance (11 vs 14). prereq "reconciled: true" only re-sums the
    same estimates; G7 needs reconciliation to provider usage/billing which requires
    usage capture (M1). Fix or annotate this aggregator before S13 reuses it.

M7. Prereg immutability is self-referential: the digest lives inside the file (anyone
    editing can recompute it); frozen_at_utc is local clock; load_and_verify does not
    check the file is committed, that frozen_at precedes the first call, or the schema;
    a frozen {} would verify; non-dict JSON raises AttributeError. Record the digest
    externally (signed tag or commit SHA) and stamp prereg_digest into every artifact.

M8. Acceptance criteria leave a claim loophole: the nine gates are process gates, none
    sets an outcome threshold; "success does not authorize replacement" refers to an
    undefined success; G6 verifies undefined denominators; G9 requires retention but
    not reporting. Fix: add a claim ceiling — allowed: descriptive per-axis/per-spec
    counts incl. inconclusives; prohibited: "candidate improves planner quality"
    (unless the pre-defined blind-rubric criterion is met), any cost-efficiency claim,
    any generalization beyond provenance, any replacement recommendation.

M9. Review is not bound to exact artifacts: bundle is partly garbled with no tests,
    runner, parsers, prompts or specs; G2/G3/G4/G6 cannot be verified from it. The
    verdict should bind to commit SHA and per-file digests.

### MINOR

- No fsync; read-back verify goes through the page cache; the json_path.exists()
  check is trivial.
- captured_at taken after the call with no start time or latency; encode("utf-8")
  can fail on lone surrogates.
- The S12 sensitivity "17/24" pools both arms and does not measure the between-arm
  difference.
- The .strip(": ") formatting in classify() is fragile.

### OBSERVATIONS (credit where due)

- Pipeline order (persist, verify, then parse) is correct, with two independently
  versioned parsers on the same raw bytes.
- Scope controls are good: no auto-expansion, exploratory scope statement, failed
  runs retained, replacement explicitly not authorized.
- Freezing with live_calls = 0 means the defects can still be fixed legitimately
  before any data exists.
- The short-output signature (B2) is a cheap, strong reason to build the blind raw
  rubric.

## Conditions (required before execution)

1. Prereg v1.1: supersede with lineage, pinning everything in B1, plus primary
   metrics, decision table, per-axis ITT denominators, claim ceiling (M8), and the
   sample-size decision.
2. Prereg anchoring: external anchor for the digest, a runner assertion that
   frozen_at precedes the first call, schema validation in load_and_verify, and no
   overwrite in freeze().
3. Raw store: key by run_id, exclusive create, append-only chained manifest, and
   tests for collision, overwrite, tamper and persist-failure.
4. Capture: full response envelope (stop_reason, usage, IDs, returned model, times)
   plus prompt digest and prereg_digest; pre-call PENDING record; terminal failure
   states; no retries.
5. Raw assessment: replace RawAssessment and classify() with a frozen, arm-blind
   rubric on raw bytes, with no default to INCONCLUSIVE_BY_EXTRACTION; pre-specify the
   primary parser.
6. Attribution: add a format-only control arm, or restrict claims to the prompt
   bundle; show the validator is schema-neutral across arms.
7. Schedule and stopping: a frozen seeded counterbalancing schedule, a stated cost
   cap, block-wise pair-preserving stopping, temperature and cache state pinned and
   recorded.
8. S12 carry-over: fix or retract the cost-per-accepted-task figure, investigate the
   recovery inconclusives (including the candidate run), reconcile costs to provider
   usage (G7), and exclude S12 from any pooled S13 analysis.
9. Re-review: supply the runner, parsers, validator, prompts, specs and tests, bound
   by commit SHA and file digests.
