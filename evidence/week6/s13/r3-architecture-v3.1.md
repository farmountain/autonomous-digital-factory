# S13-R3 — Normative Design v3.1 (consolidated + Grok closure)

Status: consolidated normative DESIGN ONLY. Supersedes r3-architecture-v3.md
(prior hash e4ed75d22eb25c972df2f464efdab729c0a36cb6ef2fdb69ef4e65b68cc1085e) — v3.1
closes Grok's six v3 findings (review: evidence/week6/s13/grok/review-v3.md). Its own
SHA-256 is recorded in r3-v3-checklist.md. NOT authorized: source-code implementation,
live planner call, evidence-store mutation, baseline replacement, candidate adoption,
production self-improvement. Grok's seven gating tests are normative IMPLEMENTATION
ACCEPTANCE CRITERIA for Phase A.

V3.1 retains all of V3-01..V3-08 from v3 with the six amendments below inlined and
mapped explicitly.

## V3.1-1 — External witness is MECHANIZED, not asserted (Grok Q1)

- The witness is a multi-party append-only store the runner CANNOT rewrite: (a)
  server-side Git with `receive.denyNonFastForwards` = true, a protected branch
  requiring two distinct review signatures (see V3.1-6) and no force, AND (b) every
  publish is signed by the runner's publish credential and the witness appends a
  counter + an externally visible timestamp.
- Local witness files are NOT used; if a reviewer-held log is used it is served read-
  only to the runner over a network boundary the runner's OS user cannot write.
- The runner holds a publish-only capability; it has NO delete/force path and no path
  to the witness storage. The witness is on a different trust domain (different host /
  different OS user).
- Falsifiable: hostile matrix (force-push, non-fast-forward, EnvironmentFile/mount
  tamper, a local witness made writable) aborts with no PENDING and produces a
  witnessed shortfall -> INVALID; a capability-isolated witness cannot be rewritten
  by the runner's user under any state.

## V3.1-2 — Per-attempt PENDING before every call (Grok Q2)

- A fresh PENDING record, carrying unit_id + attempt_no + a NEW witnessed nonce, is
  published to the witness BEFORE EVERY planner invocation, including every retry
  attempt. There is no "first-call-only" publish.
- The runner reads back its own witnessed PENDING before invoking the planner;
  absence or a post-call publish is fail-closed (run aborts -> INVALID, no call).
- Falsifiable: seeded forced retries at every attempt_no; each planner invocation must
  be preceded by a distinct witnessed PENDING (nonce consumed in the witness log);
  any call whose PENDING was not witnessed before it fails closed.

## V3.1-3 — A10 is made a hard gate for confirmatory claims (Grok Q3)

- Provider reconciliation (A10) becomes MANDATORY for any confirmatory (non-LEGACY)
  claim: a provider-signed receipt binding request-id + model snapshot + completion
  hash must be stored in CAPTURED meta and checked by the verifier.
- The verifier REJECTS a fully chain-consistent, count-matching, witness-tailed store
  if it carries no valid A10 receipt for its SEALED rows; the residual sentence
  ("unmodified since capture; NOT provider-produced") is mandatory in every report
  while unreconciled, and such rows may only support LEGACY/exploratory claims, not
  confirmatory ones.
- Falsifiable: a fabricated but internally consistent store (chain-correct,
  count-matching, witness-tailed, no A10 receipt) must FAIL at the verifier; with a
  forged/absent receipt the store cannot yield a confirmatory claim.

## V3.1-4 — Runtime integrity via mandatory content-addressed image (Grok Q4)

- The PRIMARY mechanism is a read-only, content-addressed image containing the
  interpreter, stdlib, pinned modules and native wheels; the runner executes from
  this image. Single-file-descriptor hash-or-exec (O_RDONLY|O_NOFOLLOW, executed
  bytes == hashed bytes) is retained where applicable but is NOT the primary load
  path for native/extension code.
- user-site, .pth, sitecustomize and PYTHONPATH are disabled in the image; process-
  tree / /proc maps check after start is a SUPPLEMENTARY detector, never the primary
  control. Any unexpected .so / wrapper / sitecustomize after start refuses the run
  and counts an abort.
- Falsifiable: a race mutating a pinned module between hash and exec aborts
  (executed == hashed); substituted interpreter wrapper or unexpected native
  library / sitecustomize inside the image refuses start; the image manifest (sha of
  every byte loaded) is itself pinned in the trust root.

## V3.1-5 — Online, proxy-blind validity monitor + machine-readable bias residual (Grok Q5)

- Beyond the pre-registered seeded tests, V3.1 adds an ONLINE, CONTINUOUS, proxy-blind
  differential and abort-rate monitor that runs incrementally during the experiment
  and is blind to arm and outcome proxies.
- Any detected condition EITHER above the frozen numeric thresholds OR statistically
  inconsistent with randomness (per a pre-registered test) triggers experiment
  INVALID and blocks confirmatory claims; a machine-readable bias residual is emitted
  and blocks emission even when the numeric caps are satisfied if proxy-contingent
  aborts/INCONCLUSIVE are detected.
- Economic-incentive note is documented: frozen thresholds create pressure to stay
  under the caps; therefore the monitor treats near-cap clustering (e.g. aborts
  concentrated just under the limit, or ABORTED-vs-INCONCLUSIVE swaps that keep the
  differential under 0.03) as a bias signal that blocks confirmatory claims unless a
  pre-registered exculpatory analysis clears it.
- Falsifiable: seeded corpora that abort/mark-INCONCLUSIVE using outcome proxies,
  inside all numeric thresholds and looking random under the seeded test, must still
  be INVALID by the online monitor (or blocked by the machine-readable residual).

## V3.1-6 — Two-person review MECHANIZED (Grok Q6)

- A trust-root or pin change requires a commit signed by TWO DISTINCT reviewer keys
  and a protected branch / server-side rule that rejects single-key merges and non-
  fast-forwards. The system (git server config + CI gate) REJECTS a single-credential
  change; it is not a documented-process-only check.
- Reviewer collusion is recorded as a residual (out of in-process scope; two-person
  with independent key custody and clean-clone pin re-derivation from two separate
  machines is the control).
- Falsifiable: a trust-root or pin change carrying only one distinct credential must
  be rejected by the system (server + CI), not merely by policy text; a two-key merge
  passes only after both signatures verify.

## Recovery ordering (unchanged from v3, restated)

READ-ONLY VERIFY -> RECOVER (only on a verified store) -> RE-VERIFY -> SEAL/ABORT; a
failed integrity check writes NOTHING to the failing store.

## A10 (bounded, now enforced per V3.1-3)

Captured bytes are authenticated as UNMODIFIED SINCE CAPTURE; NOT established as
PROVIDER-PRODUCED unless a provider-signed receipt (request-id + model snapshot +
completion hash) is stored in CAPTURED meta and checked by the verifier. Confirmatory
claims require that receipt; otherwise the residual sentence is mandatory and only
LEGACY/exploratory claims are permitted.

## Grok v3 findings -> closure mapping (this supersedes the v3 review record)

| Grok v3 finding | v3.0 state | v3.1 closure |
|---|---|---|
| Q1 witness append-only not mechanized | NO | V3.1-1 mechanization (denyNonFastForwards, protected branch, different trust domain, publish-only) |
| Q2 PENDING before every call incl. retries | NO | V3.1-2 per-attempt witnessed PENDING, read-back, fail-closed |
| Q3 fabricated-but-consistent history | NO (residual) | V3.1-3 A10 hard gate + verifier rejection + residual sentence |
| Q4 single-FD hash-or-exec fragile | PARTIAL | V3.1-4 mandatory content-addressed image (primary), single-FD supplementary, maps secondary |
| Q5 thresholds create incentives | YES (residual) | V3.1-5 online proxy-blind monitor + machine-readable bias residual that blocks emission |
| Q6 two-person review procedural | NO | V3.1-6 multi-key signed commits + protected branch + system rejection of single credential |

## Grok gating tests (normative IMPLEMENTATION ACCEPTANCE CRITERIA for Phase A)

1. Hostile witness matrix (force, rewrite, EnvironmentFile/mount, local file) aborts
   with no PENDING and produces a witnessed shortfall -> INVALID.
2. Per-attempt PENDING (nonce witnessed) before every planner invocation incl. all
   retries; absence or post-call publish fails closed.
3. Verifier rejects a fully chain-consistent, count-matching, witness-tailed fabricated
   store unless a valid A10 receipt is present and checked; residual sentence otherwise.
4. Single-FD (or mandatory content-addressed image) hash-or-exec race aborts
   (executed == hashed); unexpected .so / wrapper / sitecustomize refuse start; maps
   check is supplementary.
5. Selective-abort corpora inside the frozen thresholds that appear random under the
   seeded test are still INVALID (or the machine-readable bias residual blocks
   confirmatory emission).
6. Trust-root / pin change rejected by a cryptographic / multi-party mechanism (two
   distinct keys; single credential fails); two-key merge passes after both signatures.
7. All evidenced by real test output against the pinned v3.1 hash, human-reviewed,
   before any Phase A GO.

All V3-01..V3-08 from v3 remain in force except as amended above.
