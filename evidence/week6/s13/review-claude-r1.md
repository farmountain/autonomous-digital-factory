# Week 6 · S13-R1 — Independent AI re-review verdict (Claude)

Status: S13-R1 targeted re-review evidence · READ-ONLY · no code changes, no live
calls. Reviewer: Claude (Anthropic, via authenticated claude.ai session), distinct
from the implementer and acceptance-criteria author; it is NOT the human reviewer.

## Overall verdict

NOT CLEARED. The remediation is materially stronger than the original S13 design,
but none of the four high-impact findings (B2, B3, M6, M7) is fully resolved and M8
is unresolved as a control. S13 live execution remains BLOCKED pending further
remediation, the external human review, and an explicit GO.

## Finding-by-finding verdict (verbatim)

| Finding | Verdict | Evidence |
|---|---|---|
| B2 (planner quality vs parser compat) | PARTIALLY RESOLVED, residual blocker-grade | output_classification.py |
| B3 (raw store) | PARTIALLY RESOLVED, residual MAJOR | raw_store.py |
| M6 (cost) | PARTIALLY RESOLVED | cost_accounting.py, week6_s13_remediation.py, correction-record.json |
| M7 (prereg anchor) | PARTIALLY RESOLVED, core requirement unmet | preregistration.py |
| M8 (claim loophole) | UNRESOLVED as a control | claim_ceiling.py |

### B2 — PARTIALLY RESOLVED, residual blocker-grade

Resolved: no latency/cost parameter; missing bytes → INCONCLUSIVE; S12 not
reclassified. Unresolved: EXTRACTION_FAILURE is assigned by exclusion (probes
showed mid-word truncation, clarifying-question prose and short prose all →
EXTRACTION_FAILURE — a parser-side label for planning failures); "cannot"/"unable"
in the refusal tokens cause a complete plan containing "this step cannot start until
step 1" to classify as REFUSAL, which correlates with the dependency-explicit arm;
truncation is detected via chat-template leak tokens, not stop_reason; a single
`extracted` bool for two parsers so legacy/hardened results are not separated; it is
a keyword heuristic, not a blinded rubric, and nothing hash-pins it in the prereg;
no test ever returns EXTRACTION_FAILURE.

### B3 — PARTIALLY RESOLVED, residual MAJOR

Resolved: run_id scoping; exclusive create; identical outputs both retained; middle
deletion, reordering and raw edits are detected. Unresolved: truncation, rollback,
metadata edits, orphans and manifest deletion (the reviewer's matrix above).

### M6 — PARTIALLY RESOLVED

Resolved: the 2× pooled denominator bug. Unresolved: plan-length-vs-acceptance
conflation is renamed only; the prior figures in the correction record are misquoted
(reviewer cites 0.010098 / 0.007713; the arithmetic_reconciled field is hardcoded;
billing reconciliation (G7) honestly open.

### M7 — PARTIALLY RESOLVED, core requirement unmet

Resolved: overwrite refusal; non-object and empty-document validation; optional
anchor cross-check. Unresolved: the anchor is not independent (both files editable
together), not mandatory, no freeze-before-first-call assertion, and no required-field
schema validation.

### M8 — UNRESOLVED as a control

The policy list is the right content, but enforcement is ineffective (process gates
only; no mandatory reporting checkpoint; bypassable through alternate wording).

### Not evidenced in this submission

B1 (no prereg v1.1 / lineage / pinned items / v1.1 digest); M1–M5 and M9 (capture
envelope, write-ahead PENDING, format-only control or schema-neutral validator,
seeded schedule and cost cap, per-axis ITT denominators); raw_capture.py unchanged
apart from the docstring.

## Reviewer's conditions required before GO (verbatim)

B1: prereg v1.1 with lineage to v1 and its digest; pin prompt digests, spec IDs and
selection procedure, model, temperature and max_tokens, parser/validator/harness
versions, rubric digest, claim-ceiling text, cost cap, schedule seed, retry policy.
B2: EXTRACTION_FAILURE requires positive plan detection under a pre-registered,
hash-pinned, arm-blind rubric; add stop_reason and usage inputs; remove generic words
from refusal tokens; output three separate axes with legacy/hardened extraction
recorded separately; test every branch incl. the counterexamples; blinded rating of
raw bytes as the primary axis-1 outcome.
B3: hash canonical metadata and seq into the entry; give verify_chain a required
externally pinned (tail_anchor, count) committed to git; enumerate raw/ for orphans;
use fsync and atomic append; write a PENDING record before each call; make the
deprecated functions raise; add tests for deletion, reordering, truncation, rollback,
metadata edits and orphans.
M7: record the prereg digest in another trust domain (git tag or commit SHA in the
sign-off record); make the anchor non-optional in the runner, read it via git show;
assert commit time precedes the first call; validate required fields.
M6: fix or delete the misquoted "prior" figures (0.010098 / 0.007713); compute
arithmetic_reconciled instead of hardcoding; report per-run ITT and per-valid-run
cost with the sign-flip caveat; state no cost direction is claimable; keep G7 open.
M8: make the ceiling default-deny; build claims from structured fields (axis, arm,
spec, numerator, denominator incl. inconclusives); normalize text; cover prohibitions
semantically; require a criterion ID resolved against the frozen prereg; route all
reporting through one mandatory checkpoint; test against a bypass corpus.
Correction record: pin SHA-256 of S12 records.json/audit.json/script; disposition the
accepted-tasks claim and the other INCONCLUSIVE runs; relabel the "short-run
signature" as a metadata-derived hypothesis; re-review the delta bound by commit SHA
and per-file digests.

Human sign-off remains required. S13 execution BLOCKED; baseline replacement,
production self-improvement, automatic adoption, autonomous policy change NOT
AUTHORIZED.
