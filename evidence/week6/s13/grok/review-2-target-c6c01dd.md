**Independent adversarial architecture review — ADF S13-R3 (target commit c6c01dd, r3-architecture.md Revision 2)**

Read-only falsification exercise. The prior AMEND review is treated as a set of claims to be independently challenged, not as a baseline to be ratified. Guarantees are taken only as far as the text actually supports them.

### A1 — Trust channel
**(1) PARTIALLY RESOLVED**
**(2)** Revision 2 explicitly requires: human-supplied commit SHA via argv/env (never a writable file); `git rev-parse <sha>^{commit}` (not a ref name); `--no-replace-objects`; GIT_DIR/alternates ignored; signed-tag verification against a keyring outside the runner’s write scope; code + trust-root mounts read-only, write access only to the evidence directory.
**(3)** Counterexample: a P3b adversary that controls the launch environment (or a wrapper that the reviewer trusts) supplies a correctly formatted SHA that resolves, under the stated flags, to a commit the adversary previously created in a private clone and force-pushed or injected via a replace-objects side channel that the flags do not fully close when GIT_DIR is not the only possible object source (e.g., alternate object stores reachable via environment variables the design does not enumerate).
**(4)** Attack sequence: (a) adversary prepares a commit object whose tree contains a trust-root.json whose pins match the modules the adversary will later load; (b) at launch the wrapper sets the argv SHA to that object; (c) `rev-parse` + `--no-replace-objects` succeeds; (d) signed-tag check is skipped or passes against a key the adversary controls if the keyring location is not itself pinned and mounted read-only in the same breath; (e) runner proceeds.
**(5)** Acceptance test: supply a SHA that `git rev-parse --no-replace-objects <sha>^{commit}` accepts but whose blob hash does not match the human-handed-over SHA-256 of the trust-root blob; required behavior = immediate refusal with no PENDING written.
**(6)** Residual: the design never states that the human also hands over the SHA-256 of the trust-root *blob* (the prior review asked for this; Revision 2 mentions only the commit SHA). “No commit authority” as an OS property is asserted but not given an enforceable interface. The claim that the runner “cannot re-pin” is therefore not fully established.

### A2 — Independent verifier
**(1) PARTIALLY RESOLVED**
**(2)** New §6 requires a separate module, pinned at the human-held SHA, run by reviewer/CI in a clean checkout against copies of store/trust-root/checkpoint; shares no helpers with the store (or is a differential implementation). P3 guarantee restated as “detection by this verifier”; in-process guard demoted to P1/P2.
**(3)** Counterexample: the verifier is still just code. A P3b adversary who can supply the copies (or who can influence the CI checkout that the reviewer uses) can present a consistent but fabricated store + matching checkpoint. The design never specifies that the verifier must re-derive the pins from a clean clone of the exact commit the human supplied, nor that the verifier’s own binary is content-addressed and measured.
**(4)** Attack sequence: (a) adversary fabricates raw bytes + chain + checkpoint that are internally consistent; (b) supplies those copies to the verifier; (c) verifier (sharing no helpers) still only checks internal consistency; (d) it reports “valid.”
**(5)** Acceptance test: give the verifier a store whose chain is consistent with its own checkpoint but whose tail_anchor does not appear in the human-supplied, signed trust-root commit; required behavior = FAIL.
**(6)** Residual: the P3 guarantee is now “detection by this verifier,” but the design does not establish that the verifier can detect fabrication of the entire store when the adversary also controls the published checkpoint. That stronger claim is unsupported as written.

### A3 — Checkpoint cadence
**(1) PARTIALLY RESOLVED**
**(2)** Runner holds push-only capability to an append-only ref namespace (no force/delete) or a reviewer-held witness log; publishes PENDING head before the call and tail after each seal; trust root pre-declares unit schedule and expected counts so suffix deletion appears as a shortfall.
**(3)** Counterexample: the push-only capability is still held by the runner process. A P3b adversary that can delete or rewrite the remote ref after the last push (or that can delay the witness) can truncate the visible suffix. The design never requires the witness to be external to the runner’s network reachability.
**(4)** Attack sequence: (a) runner publishes tail after seal N; (b) adversary (with the push credential or with network position) replaces the ref with an earlier tip; (c) later verifier sees a shortfall that matches a preregistered schedule that the adversary also rewrote in a parallel trust-root.
**(5)** Acceptance test: after a successful seal, force the published ref to an earlier tip and re-run the verifier; required behavior = shortfall detection that marks the experiment INVALID.
**(6)** Residual: suffix truncation after the last successful publish remains possible if the adversary can rewrite the published tip. The design does not establish that the published log is append-only against the runner itself.

### A4 — One chain + recovery rules
**(1) PARTIALLY RESOLVED**
**(2)** One chain for every lifecycle record (PENDING, CAPTURED, VERIFIED, SEALED, ABORTED, RECOVERY); WAL source-of-truth declared; legal-transition table; torn-tail = strict prefix after last fsynced record → deterministic logged truncation; mid-file corruption stays FAIL; orphan raw quarantined under ABORTED; recovered rows carry recovered=true + UNKNOWN latency; ENOSPC-while-writing-ABORTED handled; recovery idempotent and logged.
**(3)** Counterexample: a crash exactly after the fsync of a CAPTURED record but before the chain append, followed by a recovery that adopts the raw bytes under a new ABORTED run_id while a concurrent second writer (possible if the single-writer lock is process-local and the adversary can spawn a second process) writes a conflicting chain entry.
**(4)** Attack sequence: (a) kill -9 after raw fsync but before chain fsync; (b) restart under a second process that ignores the lock; (c) recovery writes ABORTED while the second process writes a SEALED entry for the same raw; (d) chain now contains two terminals.
**(5)** Acceptance test: fault-inject kill -9 at every fsync boundary listed in the design; after restart the chain must contain exactly one terminal per unit and every recovered row must be marked recovered=true with UNKNOWN latency.
**(6)** Residual: the design asserts “single-writer mutex/process lock” but never specifies that the lock is cross-process and crash-safe (e.g., flock on a lock file that survives). That property is not established.

### A5 — unit_id / intention-to-treat
**(1) PARTIALLY RESOLVED**
**(2)** Prereg enumerates units and commits the arm-assignment seed; at most one non-ABORTED terminal per unit; ABORTED and INCONCLUSIVE stay in all denominators; abort-rate threshold makes the experiment INVALID; replacement policy preregistered or none.
**(3)** Counterexample: an adversary induces selective aborts on the unfavorable arm only (by killing the process on a stop_reason that the adversary can force via the provider). The abort-rate threshold is crossed for the whole experiment, but the differential abort rate is never required to be checked.
**(4)** Attack sequence: (a) on arm B, force a crash after PENDING but before CAPTURED for every unit that would have been a failure; (b) recovery marks them ABORTED; (c) overall abort rate exceeds threshold → INVALID, but the remaining SEALED rows on arm B are the successes only.
**(5)** Acceptance test: preregistered abort-rate threshold = 10 %; induce 20 % aborts on one arm only; required behavior = experiment INVALID *and* the differential abort rate itself reported as a bias signal.
**(6)** Residual: the design mentions “an abort-rate threshold” but does not require a differential (per-arm) check. Selective abort remains a viable bias channel.

### A6 — Experiment-level abandon rule
**(1) PARTIALLY RESOLVED**
**(2)** Preregistered INCONCLUSIVE-coverage thresholds per arm plus a differential check; UNKNOWN stop_reason caps completeness-dependent labels at INCONCLUSIVE; a plan-shaped prefix of truncated output never validates as a valid plan; claim denominators are all preregistered units, coverage shown.
**(3)** Counterexample: the differential check is stated but never given a numeric threshold or a required action (INVALID vs. merely reported). An adversary can keep both arms just under their individual thresholds while making the difference large.
**(4)** Attack sequence: (a) force UNKNOWN stop_reason on 9 % of arm A and 1 % of arm B; (b) both under a 10 % threshold; (c) differential is 8 points; (d) claims are still emitted with coverage numbers that look acceptable.
**(5)** Acceptance test: preregistered per-arm INCONCLUSIVE threshold = 5 % and differential threshold = 3 points; supply data that meets the per-arm numbers but violates the differential; required behavior = experiment INVALID and no confirmatory claim emitted.
**(6)** Residual: the existence of a differential check is claimed; its enforcement and the precise INVALID condition are not specified. Unsupported as written.

### A7 — S12 evidence class
**(1) PARTIALLY RESOLVED**
**(2)** S12 raw authenticated against ledger digests from a pre-S13 commit where one exists; regenerated labels LEGACY/EXPLORATORY, excluded from confirmatory gates; claim.evidence_class equals the weakest cited row; rubric frozen in the trust root before Phase C; rubric validity checked on a synthetic ground-truth corpus, never on S12.
**(3)** Counterexample: for any S12 row whose raw bytes are absent from the pre-S13 ledger, the design still permits a regenerated label (marked LEGACY). A later claim that cites only those rows can still be presented as “evidence-derived” if the evidence_class field is not enforced as a hard gate on the report emitter.
**(4)** Attack sequence: (a) Phase C regenerates labels for rows lacking ledger digests; (b) those labels are marked LEGACY; (c) a claim is constructed whose evidence_class is set to LEGACY; (d) the emitter, if it only checks that the field is present, emits the claim.
**(5)** Acceptance test: attempt to emit a confirmatory (non-LEGACY) claim that cites any row whose raw is not authenticated against a pre-S13 ledger digest; required behavior = rejection.
**(6)** Residual: the design says “excluded from confirmatory gates” but never states that the emitter or the verifier must refuse a claim whose evidence_class is LEGACY when the claim is labeled confirmatory. That enforcement is not established.

### A8 — Claims recomputed, not asserted
**(1) PARTIALLY RESOLVED**
**(2)** Numerator/denominator must equal a recount from SEALED rows; approval record is a chained digest of canonical claim, chain anchor and prereg digest; emitter renders only from an approved record (sole write access or verifier rejects any report lacking a valid approval); every gate reported (PASS/FAIL/INCONCLUSIVE), no free-text path; typing hardened (bool rejected, denominator ≥ 1, integer cross-multiplication, frozen immutable objects, enum/regex on strings).
**(3)** Counterexample: the recount is performed by the same process that later writes the approval record. A P3b adversary can recount, then rewrite the SEALED rows (if the chain is not yet sealed to the external checkpoint) before the approval digest is computed, producing a consistent but false claim.
**(4)** Attack sequence: (a) compute a favorable recount; (b) delete two unfavorable SEALED rows and adjust the chain (possible before the post-seal publish); (c) write the approval digest over the new chain; (d) emit the report.
**(5)** Acceptance test: after a set of SEALED rows, alter one raw byte and recompute the claim; required behavior = approval record fails verification against the chain anchor.
**(6)** Residual: “claims recomputed, not asserted” is true only relative to the chain that exists at the moment of approval. If the chain can still be rewritten, the recomputation is not a protection. Not fully established.

### A9 — Pin set and load-time gaps
**(1) PARTIALLY RESOLVED**
**(2)** Pin set widened to parser versions, plan grammar, prereg schema, price table, independent verifier, dependency lockfile, interpreter and git versions; hash the bytes actually loaded (read, hash, then exec) or run from a read-only content-addressed image; user-site/.pth/sitecustomize/PYTHONPATH disabled; model snapshot id and provider request-id recorded in meta; allowed model ids pinned.
**(3)** Counterexample: “hash the bytes actually loaded” is a TOCTOU race. An adversary with write access to the evidence directory (or to a shared volume) can replace the module between the hash and the exec. The design never requires that the hash and the exec occur under a single open-file-description with O_RDONLY and no intervening close.
**(4)** Attack sequence: (a) runner opens, reads, hashes the module; (b) adversary replaces the file; (c) runner execs the new bytes; (d) the pin check has already passed.
**(5)** Acceptance test: instrument a race that replaces a pinned module between hash and exec; required behavior = the executed bytes must match the hash or the run is aborted.
**(6)** Residual: the TOCTOU window is acknowledged in the threat-model addendum but not closed by a concrete mechanism in the design text. Unsupported.

### A10 — Provider-response provenance
**(1) PARTIALLY RESOLVED**
**(2)** Dedicated API key; provider-side request count and usage reconciled against the PENDING count. If this cannot be established, the residual is stated outright: raw bytes are authenticated as unmodified since capture, NOT as provider-produced.
**(3)** Counterexample: the reconciliation is optional. When it is not performed, a P3b adversary (or a motivated analyst) can inject fabricated raw bytes that pass the chain and checkpoint checks. The design correctly states the residual, but the P3 guarantee elsewhere in the document still reads as if the raw bytes are “provider-produced.”
**(4)** Attack sequence: (a) skip the provider-key reconciliation; (b) write fabricated raw bytes + matching chain entry; (c) seal and publish; (d) verifier reports the chain consistent.
**(5)** Acceptance test: run with A10 disabled; inject a raw file that never left the local machine; required behavior = the verifier must emit the explicit residual statement and must not claim “provider-produced.”
**(6)** Residual (explicitly supported by the text): without A10, the strongest claim that is established is “bytes unchanged since capture.” The stronger claim “these bytes were produced by the provider” is not established. This is the correct reading; any text that blurs the distinction is overclaiming.

### Required list
- Nonce/timebound separation: **PARTIALLY RESOLVED**. The text states the separation and that expiry is not enforced against the runner’s wall clock, but does not specify the witness mechanism for nonce consumption.
- P3-capability adversarial tests: **UNRESOLVED** as a design requirement. The tests are listed but not bound as a gate that must pass before any implementation is considered complete.
- §7 refusal semantics: **PARTIALLY RESOLVED**. Recovery is correctly described as having effects (ABORTED/QUARANTINE) and as idempotent; a failed integrity check writes nothing to the failing store. The truncated-text repair is present.
- Phase-plan ordering (A0, rubric pin before C, design approval ≠ authorization): **RESOLVED** in the text.
- Capability matrix + P3a/P3b split: **RESOLVED** in the threat-model section.

### Overall verdict
**(i) AMEND**
The amendments close several of the original gaps on paper, but multiple P3-relevant mechanisms remain underspecified or still contain TOCTOU, selective-abort, and fabrication windows. The design is not yet strong enough to approve for implementation.

**(ii) Three most dangerous residual holes (ranked)**
1. Fabrication of raw bytes that are chain-consistent when A10 is not enforced (the “bytes unchanged since capture” vs. “provider-produced” distinction is stated but not mechanically enforced as a hard gate).
2. Selective abort + incomplete differential checks (A5/A6) that can bias results while still producing a formally valid chain.
3. TOCTOU between hash and exec of pinned modules (A9) plus the incomplete externalization of the checkpoint publish capability (A3).

**(iii) Falsifiable acceptance tests that must gate implementation**
- A1 blob-hash mismatch → refusal, no PENDING.
- A2 verifier given a chain-consistent store whose tail is absent from the human-signed trust-root → FAIL.
- A3 published ref rewritten to earlier tip → shortfall → INVALID.
- A4 kill -9 at every fsync boundary → exactly one terminal per unit, recovered=true, UNKNOWN latency.
- A5/A6 selective abort or differential INCONCLUSIVE above threshold → INVALID, no confirmatory claim.
- A7 confirmatory claim citing unauthenticated S12 raw → rejection.
- A8 altered raw after recount → approval digest fails.
- A9 hash/exec race → executed bytes must match hash or abort.
- A10 disabled + locally fabricated raw → explicit residual statement, never “provider-produced.”

**(iv) Unsupported guarantees as written**
- “A P3 adversary cannot produce a valid, SEALED report without detection” — not established once the adversary can also publish the checkpoint or skip A10.
- “No module trusts its own outputs” — the recount-and-approve step in A8 is still performed by the same process that owns the chain until the external publish.
- Full independence of the verifier from the runner’s environment — asserted but not given a concrete measurement or clean-clone re-derivation requirement.