I have the full design (r3-architecture.md Revision 2 at 8e8a28d6) and Claude’s condensed final review in the query. No external fetch is required. Below is an independent adversarial falsification of the ten points. I treat only mechanisms that are actually stated in the text as present; I do not infer missing contracts or assume implementation will close gaps.

### 1) Is the independent verifier genuinely OUTSIDE the runner’s trust boundary?
**PARTIALLY RESOLVED**

**Evidence:** A2 describes “Independent verifier (separate module, pinned at the human-held SHA) run by the reviewer/CI in a clean checkout against copies of the store, trust root and checkpoint; shares no helpers with the store (or is a differential second implementation).” The P3 guarantee is restated as “detection by this verifier.” The §5/§7 in-process guard is demoted. No verifier contract, input/output schema, or non-interference proof appears in the text. Claude correctly flags “no verifier contract in text.”

**Attack sequence:** Runner and verifier share a helper that both use for chain parsing. Attacker (P3b with evidence-dir write) supplies a store that passes the helper’s parser but fails a differential implementation. Reviewer runs the shared-helper verifier and accepts. Alternatively, the “clean checkout” still loads the same lockfile the runner poisoned via a dependency that both resolve.

**Falsifiable acceptance test:** Supply a store that is valid under the shared helper but invalid under a second independent parser (different language or differential implementation). Verifier must reject. Input: two parsers + store. Required behavior: verifier returns FAIL and does not emit APPROVED.

**Residual risk:** Without a published contract and a forced differential implementation, the verifier can share the runner’s bugs. “Outside the trust boundary” is aspirational until the contract exists and is itself pinned.

### 2) Is the evidence lifecycle crash-safe against rollback, fabrication and truncation?
**PARTIALLY RESOLVED**

**Evidence:** Lifecycle PENDING → CAPTURED → VERIFIED → SEALED. A4 adds one chain for every record, WAL source-of-truth, legal-transition table, torn-tail = strict prefix after last fsynced record, orphan raw quarantined, recovered=true + UNKNOWN latency, ENOSPC handling, idempotent recovery. A3 adds checkpoint cadence with push-only or witness log. No complete transition table or exact WAL-to-chain mapping is in the text. Claude: “chain/transitions not fully specified.”

**Attack sequence:** Kill -9 after fsync of raw bytes but before fsync of manifest line. Recovery treats the torn tail as prefix and logs truncation, but an adaptive attacker who can also write the evidence dir later appends a fabricated CAPTURED that reuses the orphaned raw under a new run_id. Or suffix-truncate the manifest after the last published checkpoint while the in-process recovery has not yet re-verified against the external checkpoint.

**Falsifiable acceptance test:** Inject kill -9 at every fsync boundary listed in A4 (raw, manifest, WAL, ABORTED write). After each, restart recovery. Required behavior: either the record is absent (strict prefix) or the run is ABORTED with recovered=true; no SEALED record appears without a matching external checkpoint. Fabricated raw with valid chain must be detected or explicitly residual under A10.

**Residual risk:** Without the full transition table and the external checkpoint being mandatory before any SEAL, rollback/truncation windows remain. Fabrication of raw that never hit the provider is still residual (see A10).

### 3) Can recovery modify evidence before integrity verification? (Claude says §7(c) does)
**UNRESOLVED**

**Evidence:** Claude’s new defect is correct and not closed by the text. §7 revision states: “(c) evidence store passes the pre-run integrity check against the committed checkpoint, having first settled recovery (idempotent), with ABORTED records written for any unresolved PENDING/CAPTURED — so step-5 effects are ABORTED/QUARANTINE records, not NO_EFFECT.” And “a failed integrity check writes nothing to the failing store.” These two sentences contradict. Recovery writes ABORTED before the integrity check that would have rejected the store.

**Attack sequence:** Attacker with evidence-dir write plants a store that fails the external-checkpoint integrity check. Runner starts, recovery writes ABORTED/QUARANTINE records into the failing store (modifying it), then the integrity check fails. The store has been mutated by the runner before the check that should have been read-only. Later a second process sees the mutated store.

**Falsifiable acceptance test:** Input: store whose committed checkpoint does not match the on-disk chain. Required behavior: runner performs only read-only verification, writes nothing (including no ABORTED), returns FAIL, and leaves the store byte-for-byte unchanged. Any write before the integrity check must cause the test to fail.

**Residual risk:** The ordering bug is still present in the design text. Until the required order is “read-only verify → recover only on verified store → re-verify,” recovery can alter evidence.

### 4) Does experiment-level INCONCLUSIVE handling create selection bias?
**PARTIALLY RESOLVED**

**Evidence:** A5 adds intention-to-treat, at most one non-ABORTED terminal per unit, ABORTED and INCONCLUSIVE stay in all denominators, abort-rate threshold makes experiment INVALID. A6 adds preregistered INCONCLUSIVE-coverage thresholds per arm plus differential check, UNKNOWN stop_reason caps completeness-dependent labels at INCONCLUSIVE, claim denominators are all preregistered units. No numeric thresholds or exact differential statistic are specified.

**Attack sequence:** Attacker induces selective aborts on one arm (e.g., by resource exhaustion that hits only the more expensive arm) until the abort-rate threshold is approached but not crossed, then stops. The remaining non-ABORTED units are a biased sample; the design still allows the experiment to be VALID if the threshold is not hit. Differential INCONCLUSIVE check is mentioned but not defined.

**Falsifiable acceptance test:** Input: prereg with fixed units and abort-rate threshold T. After runs, arm A has abort rate just below T, arm B far below. Required behavior: either the experiment is INVALID or the differential check fails and claims are capped at INCONCLUSIVE. No claim may treat the surviving units as a complete sample.

**Residual risk:** Without concrete thresholds and a defined differential test, selection bias via selective abort remains possible below the threshold.

### 5) Is the rubric genuinely independent of the historical S12 labels?
**PARTIALLY RESOLVED**

**Evidence:** A7: S12 raw authenticated against pre-S13 ledger digests where one exists; regenerated labels are LEGACY/EXPLORATORY, excluded from confirmatory gates; claim.evidence_class equals weakest cited row; rubric frozen in trust root before Phase C; rubric validity checked on a synthetic ground-truth corpus, never on S12. Claude: “synthetic rubric freeze must precede Phase C.”

**Attack sequence:** Rubric is developed and iterated while the analyst can still see the S12 raw outputs (even if labels are not used). The synthetic corpus is generated after that exposure and can be tuned to match patterns observed in S12. The freeze happens, but the rubric already embeds S12 knowledge. Phase C then “validates” against a corpus that was shaped by S12.

**Falsifiable acceptance test:** Input: synthetic corpus generated and frozen before any S12 raw is accessible to the rubric author. Required behavior: rubric pin in trust root precedes any access to S12 raw; any later change to rubric voids Phase C. Test must fail if the synthetic corpus can be shown to have been influenced by S12 patterns.

**Residual risk:** The design states the requirement but does not specify the process control that prevents the analyst from seeing S12 before the freeze. Procedural, not mechanical.

### 6) Does claim authorization verify TRUTH (recount) not just data types?
**PARTIALLY RESOLVED**

**Evidence:** A8: “Claims recomputed, not asserted: numerator/denominator must equal a recount from SEALED rows; the approval record is a chained digest of canonical claim, chain anchor and prereg digest; the report emitter renders only from an approved record.” Typing hardened. No exact recount algorithm or canonical serialization is specified. Claude marks A8 RESOLVED; the mechanism is only sketched.

**Attack sequence:** Attacker supplies SEALED rows whose meta fields pass type checks. The recount function (shared or buggy) counts a subset that the attacker controls via a meta field the recount does not fully re-derive from raw. Approval record is emitted. Emitter renders the claim. Independent verifier later fails, but only if it re-implements the recount differently.

**Falsifiable acceptance test:** Input: set of SEALED rows. Required behavior: any claim whose numerator/denominator does not exactly equal a full recount of those rows (performed by code that does not share helpers with the emitter) is rejected. Free-text or non-recounted numeric claims must FAIL.

**Residual risk:** Without a specified recount that the independent verifier re-executes, “recomputed” can still be an assertion that happens to type-check.

### 7) Does runtime pinning close supply-chain and execution-environment bypasses?
**PARTIALLY RESOLVED**

**Evidence:** A9: parser versions, plan grammar, prereg schema, price table, independent verifier, dependency lockfile, interpreter and git versions all pinned; hash the bytes actually loaded (read, hash, then exec) or run from a read-only content-addressed image; user-site, .pth, sitecustomize and PYTHONPATH disabled; model snapshot id and provider request-id recorded; allowed model ids pinned. No complete pin schema or TOCTOU window closure for the “read, hash, then exec” path is given.

**Attack sequence:** Attacker with code-write but not trust-root commit replaces a .so that the interpreter loads after the Python-level hash check (native extension loaded via a path not covered by the pin). Or uses a symlink that O_NOFOLLOW does not catch because the pin check follows a different path. PYTHONPATH is disabled but sitecustomize is injected via a different mechanism that the design does not list.

**Falsifiable acceptance test:** Input: environment with a modified native library or an unexpected sitecustomize that is not in the pin set. Required behavior: runner refuses to start (hash mismatch or unexpected load). Test must also cover the window between hash and exec.

**Residual risk:** Pin set is widened but not proven complete; TOCTOU and native-code bypasses remain possible until the load path is fully specified and tested.

### 8) Are provider-provenance claims appropriately bounded (unchanged vs provider-produced)?
**RESOLVED (bounded)**

**Evidence:** A10: “If this cannot be established, the residual is stated outright: raw bytes are authenticated as unmodified since capture, NOT as provider-produced.” Dedicated API key and reconciliation against PENDING count are promoted to a provenance control. Claude: A10 RESOLVED-bounded. The design explicitly bounds the claim.

**Attack sequence:** Attacker fabricates raw bytes, writes a valid chain, and never calls the provider. Without A10 reconciliation the chain is valid. With the residual stated, any claim of “provider-produced” is disallowed.

**Falsifiable acceptance test:** Input: store with valid chain but provider request count ≠ PENDING count (or no provider reconciliation). Required behavior: reports may claim “unmodified since capture” only; any stronger provenance claim is rejected by the emitter/verifier.

**Residual risk:** Low for the bounded claim. The residual is explicit. Remaining risk is operational (whether the dedicated key and reconciliation are actually used).

### 9) Are the capability matrix and two-person review sufficient?
**PARTIALLY RESOLVED**

**Evidence:** Threat model replaces P3/P4 with a capability matrix (axes: code write, trust-root commit, checkpoint publish, evidence-dir write, provider key, OS exec). P3a/P3b split. Two-person review added; reviewer re-derives pins from a clean clone. Claude: “axes only, no row table.” No matrix rows showing which combinations are in-scope vs residual appear in the text.

**Attack sequence:** Attacker has code-write + evidence-dir write but not trust-root commit or checkpoint publish. The design claims detection by the independent verifier. Without rows, it is unclear whether this combination can still forge a SEALED record that the verifier (if it shares any code) accepts, or whether two-person review is mandatory for every trust-root update.

**Falsifiable acceptance test:** Input: the six axes. Required behavior: a complete matrix (every non-empty subset) with an explicit in-scope / residual / detection-mechanism cell. Two-person review must be required for any trust-root or pin change; single-reviewer change must be rejected by process.

**Residual risk:** Axes without rows leave the threat model incomplete. Two-person review is stated but not mechanically enforced.

### 10) Are Claude’s two condition gates complete and testable?
**PARTIALLY RESOLVED**

**Evidence:** Claude’s Gate1 = one consolidated hash-pinned v3 design evidencing verifier contract, store spec, §7 ordering, matrix rows, prereg re-freeze, rubric-freeze-before-C, A0 ceremony. Gate2 = implementation invariants (publish head at CAPTURED; no retry after CAPTURED; emitter exclusivity + verifier rejection; integer-rational cost typing; A10 residual verbatim; seeded-fault corpus; two-person review; witness timestamps; expanded pin schema). The gates are listed; they are not yet present in a single artifact, and several items (verifier contract, full store spec, matrix rows, §7 ordering fix) are still missing from the current text.

**Attack sequence:** Implement against the current Revision 2 text. The §7(c) ordering bug remains, the verifier has no contract, and the matrix has no rows. Gate1 is not satisfiable because the required content does not exist. Gate2 items cannot be tested until Gate1 is met.

**Falsifiable acceptance test:** Gate1 input: a single document whose SHA-256 is recorded. Required content must include: (a) full verifier contract + differential requirement, (b) complete legal-transition table and WAL mapping, (c) §7 order “read-only verify → recover → re-verify” with no writes before integrity check, (d) full capability-matrix rows, (e) explicit rubric-freeze-before-any-S12-access process. Human reviewer must confirm all are present before Gate1 passes. Gate2 tests must be executable against an implementation that only exists after Gate1.

**Residual risk:** Gates are well-specified by Claude but not yet met. Treating the current text as ready for implementation would skip them.

### Overall verdict: AMEND (design only)

The design has improved substantially from the prior AMEND, and several items (A10 bounding, intention-to-treat, pin widening, demotion of in-process guard) are real advances. However, three structural holes remain that Claude’s APPROVE-WITH-CONDITIONS under-weights:

1. **§7 recovery-before-integrity ordering bug** (point 3) — still present and allows mutation of a failing store.
2. **Independent verifier has no contract and no forced differential implementation** (point 1) — “outside the trust boundary” is not yet mechanically true.
3. **Capability matrix lacks rows and several specs (transitions, recount, pin load path) remain incomplete** (points 2, 6, 7, 9) — detection claims are not fully falsifiable.

Claude’s Gate1 and Gate2 are the right shape but are not satisfied by the current text. Implementation must not start until a v3 design artifact closes the ordering bug, supplies the verifier contract, completes the matrix rows, and freezes the remaining specs.

**Acceptance tests that must gate implementation:**
- Read-only integrity check before any recovery write (point 3 test).
- Differential verifier rejects a store that a shared helper accepts (point 1 test).
- Full capability-matrix rows reviewed by two persons (point 9 test).
- Kill-9 / fault-injection corpus at every fsync boundary produces only ABORTED or strict-prefix truncation (point 2 test).
- Rubric pin precedes any S12 raw access, validated on pre-frozen synthetic corpus only (point 5 test).

Until those pass on the design artifact itself, the residual risk of a P3b adversary producing an undetected SEALED report, or of recovery mutating evidence, remains too high for implementation authorization.