# Grok — v3 adversarial re-review (read-only falsification)

Target: exact normative v3 (SHA-256 e4ed75d22eb25c972df2f464efdab729c0a36cb6ef2fdb69ef4e65b68cc1085e, commit d61ca2d3) + appended checklist.
Reviewer: Grok (xAI). Verdict: AMEND (design only; not APPROVE, not REJECT). Re-review received verbatim from the user.

## Six-question verdicts (verbatim, condensed)

1) External witness genuinely append-only and inaccessible to the runner's write authority?
   NO (not guaranteed by the text). V3-01 asserts "cannot force/rewrite" but never specifies the
   concrete enforcement (server-side hook, capability drop, multi-party append, or hardware-backed
   append-only); capability matrix treats {C,E,W} and supersets as residual (witness-compromise).
   Attack: runner with any write path to the witness (compromised credentials, EnvironmentFile race,
   local append-only file not capability-isolated, or a Git remote without protected-branch / hook
   enforcement) force-pushes/rewrites the tip or withholds the publish; ordering claims collapse.
   Falsifiable test: hostile matrix (non-fast-forward/force on an already-published tip, EnvironmentFile
   and mount tampering, local witness writable) must fail closed -> any success INVALID.

2) PENDING checkpoint published before every planner call including retries?
   NO (text incomplete). V3-01/V3-04 say "before the first call"/"before call" (singular) and
   "tail after each seal"; publish-at-CAPTURED closes only the seal-to-publish window, not the
   pre-call window on retries. Attack: a unit's first call aborts after CAPTURED; a retry (new
   attempt_no) is issued without a new witnessed PENDING (nonce consumption); second attempt's
   evidence is fabricated or withheld; shortfall detection only fires if the expected tail is missing.
   Falsifiable test: forced retries at every attempt_no; a distinct witnessed PENDING must exist
   before the planner is invoked for that attempt; absence or post-call publish -> INVALID.

3) Can the independent verifier detect a fabricated but internally consistent evidence history?
   NO (explicit accepted residual). V3-04: "Fabricated raw with valid chain | only A10 provider
   reconciliation; otherwise residual stays explicit." Verifier catches chain breaks, count mismatches,
   missing witness tail, recount disagreements; it cannot detect content that is internally consistent,
   chain-linked, count-matching, and tail-published. That is left to A10.
   Attack: runner (or C+E collusion) fabricates SEALED rows that hash-chain correctly, match expected
   counts, and publishes the matching tail; verifier on a clean clone accepts.
   Falsifiable test: a fully consistent fabricated store whose tail is in the witness and whose counts
   match the trust root must still FAIL unless a valid A10 receipt is present and checked.

4) Single-file-descriptor hash-or-exec implementable for the chosen runtime?
   PARTIAL / FRAGILE (Python implied). O_NOFOLLOW + single-FD is Linux-specific; importlib, extension
   modules and stdlib do not naturally use a single caller-held FD; native wheels/.so can load after the
   check window or via other paths; the content-addressed-image alternative is optional; /proc/maps is
   detection after start, not prevention. Attack: replace a pinned module between open and exec (TOCTOU),
   inject .so/sitecustomize after the maps snapshot, or substitute an interpreter wrapper not fully
   covered by the pin. Falsifiable test: race that mutates a pinned module (incl. native) after open
   before exec -> executed bytes must equal hashed bytes or abort before any planner call; substituted
   wrapper / unexpected library refuses start.

5) Fixed thresholds (INCONCLUSIVE <=0.05, differential <=0.03, abort <=0.10) create unintended
   incentives or distort ITT?
   YES (bounded bias residual explicitly acknowledged; incentives exist). Incentives: stay just under the
   numeric caps by selectively aborting/labeling units that would hurt the claim (outcome proxies);
   prefer ABORTED over INCONCLUSIVE (or vice versa) to keep the differential under 0.03; the "non-random"
   detection is a seeded corpus test, not an online, continuous, proxy-blind procedure, so real selective
   abort that looks random can stay inside the bound. Falsifiable test: seeded corpora that abort or mark
   INCONCLUSIVE using outcome proxies, staying inside all thresholds and looking random under the
   selective-abort test, must still be INVALID (or the residual must block confirmatory claims).

6) Two-person review provides genuine separation of duties?
   NO (process assertion only). "Rejected by process" is not mechanized: no multi-sig on the trust-root
   commit, no protected branch requiring two distinct keys, no cryptographic threshold; a single person
   who controls the repo or the process checklist can commit a change; two-reviewer collusion unaddressed.
   Falsifiable test: a trust-root or pin change with only one distinct human credential/signature must be
   rejected by the SYSTEM, not merely by policy documentation.

## Overall design verdict

AMEND (design only). Not APPROVE, not REJECT: core intent and many residuals are explicit, but the six
items above are not closed by the text as written.

Three most dangerous residual holes (ranked):
1. Witness accessibility/forceability (Q1) + missing mandatory per-attempt PENDING (Q2) — a runner with
   any publish path can withhold or rewrite the authoritative ordering.
2. Fabricated-but-internally-consistent evidence history is an accepted residual unless A10 is made
   mandatory and enforced (Q3); the verifier alone is insufficient.
3. Two-person review is procedural only (Q6) combined with the bounded selective-abort residual inside
   the fixed thresholds (Q5) — human process and numeric caps do not eliminate single-actor or colluding
   bias on the trust root or the ITT population.

## Gating acceptance tests that must gate Phase A (in addition to the existing checklist items)

- Full hostile witness matrix (force, rewrite, EnvironmentFile/mount, local file) must abort with no
  PENDING and produce a witnessed shortfall -> INVALID.
- Explicit per-attempt PENDING publication (nonce witnessed) before every planner invocation including
  all retries; absence fails closed.
- Verifier must reject a fully chain-consistent, count-matching, witness-tailed fabricated store unless a
  valid A10 provider receipt is present and checked; residual sentence mandatory otherwise.
- Single-FD (or mandatory content-addressed image) hash-or-exec race must abort; unexpected .so /
  wrapper / sitecustomize refuse start; maps check is necessary but not sufficient.
- Selective-abort corpora that stay inside 0.05/0.03/0.10 and appear random under the seeded test must
  still invalidate confirmatory claims (or make the bias residual block emission).
- Trust-root / pin change must be rejected by a cryptographic or multi-party mechanism, not only by
  documented process; a single-credential change fails.
- All of the above evidenced by real test output against the pinned v3 hash, human-reviewed, before any
  Phase A GO. Live calls, store mutation, and baseline replacement remain unauthorized.
