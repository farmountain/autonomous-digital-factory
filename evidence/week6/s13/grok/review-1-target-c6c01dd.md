**Independent adversarial architecture review — ADF S13-R3 (READ-ONLY)**
**Target:** r3-architecture.md (Revision 2 amendments A1–A10 + Required) at c6c01dd
**Stance:** Falsification. Prior AMEND is not ratified. Design approval is not implementation or live-call authorization.

For each item: status, evidence from the amended text, concrete counterexample, attack sequence, falsifiable acceptance test, residual risks.

### A1 — Trust channel (argv/env SHA, rev-parse ^{commit}, --no-replace-objects, external keyring, blob SHA-256, RO mounts)
**PARTIALLY.**
Evidence: Explicit launch channel, rev-parse constraints, blob hash dual-binding, and OS-level RO for code + trust-root are stated.
Counterexample: Runner process is started under a container or systemd unit whose EnvironmentFile or argv is writable by the evidence-dir owner (or by a parent process that also has evidence-dir write). A forged SHA is injected; the subsequent `git rev-parse <forged>^{commit}` succeeds against a local replace or alternate that the “ignore GIT_DIR” flag does not fully suppress when GIT_OBJECT_DIRECTORY is set.
Attack sequence: (1) P3b writes a malicious trust-root blob into a parallel object store; (2) sets GIT_OBJECT_DIRECTORY + argv SHA at process start (before any A1 check); (3) blob SHA-256 check is performed after the object is already resolved from the injected store.
Acceptance test: Launch under a deliberately hostile argv/env/GIT_* matrix (including GIT_OBJECT_DIRECTORY, GIT_ALTERNATE_OBJECT_DIRECTORIES, and a writable EnvironmentFile) and require the entrypoint to abort with a distinct “trust-channel violation” before any git rev-parse.
Residuals: The design still treats “argv/env” as a trusted channel; no attestation of the launch environment itself; signed-tag keyring location is “outside runner write scope” but not pinned to a specific, immutable path or TPM-backed key.

### A2 — Independent verifier (separate module, pinned SHA, clean checkout, no shared helpers)
**PARTIALLY.**
Evidence: Verifier is required to be a distinct module, pinned, run by reviewer/CI on copies.
Counterexample: Verifier and store share a common crypto/serialization library (or the same Python interpreter + lockfile). A supply-chain or TOCTOU bug in that library produces identical false-negative results on both.
Attack sequence: P3a injects a malicious wheel via a writable user-site that survives the “disable user-site” claim (see A9); both store and verifier load it and accept a forged chain.
Acceptance test: Differential test suite where the verifier is forced to use a completely independent implementation of hashing, serialization, and git object parsing; any shared helper must be listed and itself pinned + dual-implemented.
Residuals: “Shares no helpers” is not mechanically enforced; the design still allows the same language runtime. P3 guarantee is restated as “detection by this verifier,” but the verifier’s own trust is circular if the pin is only in the trust root that the verifier is checking.

### A3 — Checkpoint cadence + external witness / append-only ref
**UNRESOLVED.**
Evidence: Push-only publish of PENDING head and post-seal tail is required; trust root pre-declares expected counts.
Counterexample: After the last published checkpoint the runner truncates the evidence dir to the checkpointed prefix, fabricates a new suffix that matches the pre-declared count, and never publishes the new tail. The external witness sees only the old checkpoint.
Attack sequence: (1) Legitimate run reaches checkpoint N; (2) kill -9; (3) delete all records after N; (4) write fabricated CAPTURED/SEALED records whose count matches the pre-declared schedule; (5) refuse to push the new tail. Verifier that only checks against the last published checkpoint accepts the truncated+fabricated store.
Acceptance test: Automated fault-injection that (a) publishes a checkpoint, (b) truncates after it, (c) injects a count-matching fabricated suffix, (d) withholds the next publish, and (e) requires the independent verifier to FAIL.
Residuals: No mandatory witness log that is itself append-only and outside the runner’s push capability; “expected counts” can be satisfied by fabrication if the tail is not forced.

### A4 — Single chain for all lifecycle records, torn-tail, orphan quarantine, idempotent recovery
**PARTIALLY.**
Evidence: Chain covers PENDING through RECOVERY; torn-tail = strict prefix; orphans → ABORTED.
Counterexample: Mid-file corruption that is a valid prefix of a later legitimate record (or a carefully crafted torn write that the “last fsynced” detection treats as complete). Recovery adopts it under a new run_id.
Attack sequence: (1) Write a partial SEALED record whose bytes are a prefix of a future legitimate record; (2) crash before fsync of the next record; (3) recovery sees a “valid prefix,” truncates, then later re-plays or adopts the partial under a recovered=true flag that downstream claims ignore.
Acceptance test: Fault-injection at every fsync boundary (including the exact byte offset of a record terminator) plus a test that any recovered row is excluded from confirmatory denominators unless an explicit preregistered recovery policy says otherwise.
Residuals: “Deterministic logged truncation” still loses the distinction between crash and deliberate truncation; ENOSPC-while-writing-ABORTED can leave the store in a state where the next recovery cannot decide whether to retry the ABORTED write.

### A5 — unit_id / attempt_no, intention-to-treat, abort-rate threshold
**PARTIALLY.**
Evidence: At most one non-ABORTED terminal per unit; ABORTED/INCONCLUSIVE stay in denominators; abort-rate threshold → INVALID.
Counterexample: Selective abort of units whose intermediate CAPTURED bytes would have failed the rubric. The abort rate stays under threshold; the remaining SEALED units are biased.
Attack sequence: Classifier (or a monkey-patched stop_reason path) forces ABORTED on any unit whose raw output matches a pre-computed “bad” pattern; the abort-rate gate is computed only on final terminals, so the bias is invisible.
Acceptance test: Adversarial corpus in which a known fraction of units are selectively aborted after CAPTURED but before SEALED; require the experiment to be marked INVALID even when the numeric abort rate is below threshold if the aborted set is non-random w.r.t. arm or outcome proxies.
Residuals: No statistical test for differential abort by arm is mandatory; “replacement policy preregistered or none” is not itself chained into the approval record.

### A6 — Experiment-level INCONCLUSIVE thresholds + differential check
**PARTIALLY.**
Evidence: Per-arm coverage thresholds and a differential check are required; UNKNOWN stop_reason caps labels.
Counterexample: Thresholds are set after a dry-run on a subset of units (or the differential check uses a weak test that a motivated analyst can pass).
Attack sequence: Run a small pilot, observe which arm produces more INCONCLUSIVE, raise that arm’s threshold in a “clarifying” commit that is still accepted as the trust root, then run the confirmatory set.
Acceptance test: Trust-root must contain the exact numeric thresholds before the first PENDING; any later change voids the experiment. Differential check must be a pre-registered statistical procedure whose p-value / confidence interval is itself a typed claim.
Residuals: “Differential check” is named but not specified; coverage can still be gamed by inducing UNKNOWN stop_reason on one arm.

### A7 — S12 evidence class, LEGACY/EXPLORATORY, rubric freeze before Phase C
**PARTIALLY.**
Evidence: S12 raw authenticated against pre-S13 ledger where it exists; labels excluded from confirmatory gates; rubric frozen in trust root before C.
Counterexample: No pre-S13 ledger digest exists for a subset of S12 rows. Those rows are still used to tune the rubric (or the synthetic corpus) that is later frozen.
Attack sequence: Analyst iterates rubric on the S12 rows that lack ledger digests, freezes the resulting rubric, then claims the freeze happened “before Phase C.”
Acceptance test: Every S12 row cited anywhere must either (a) have a matching pre-S13 ledger digest or (b) be explicitly excluded from all rubric-development artifacts with a chained proof of exclusion. Rubric validity corpus must be generated from a seed that is itself in the trust root.
Residuals: “Where one exists” leaves a hole; contamination can occur via the synthetic corpus construction process even if the final rubric hash is frozen.

### A8 — Claims recomputed from SEALED rows; approval is chained digest; emitter sole-writer or verifier-enforced
**PARTIALLY.**
Evidence: Numerator/denominator must equal recount; approval record is chained; no free-text path.
Counterexample: Recount is performed by the same module that wrote the SEALED rows (or shares its counting logic). A bug or monkey-patch that under-counts ABORTED units produces a matching but false claim.
Attack sequence: Patch the recount function and the SEALED writer to both ignore a class of units; approval digest matches; verifier that re-implements counting differently is not mandatory.
Acceptance test: Independent verifier must re-derive every numerator/denominator from raw SEALED records using its own counting code; any discrepancy → FAIL. Approval record must include the verifier’s own digest of the recount.
Residuals: “Sole write access to the report location” is an OS claim that is not verified at runtime; a second process with the same UID can still write a report that the verifier is never asked to check.

### A9 — Widened pin set, hash-bytes-actually-loaded, disable user-site/.pth/PYTHONPATH, model snapshot + request-id
**PARTIALLY.**
Evidence: Parsers, grammar, schema, price table, verifier, lockfile, interpreter, git are listed; load-time hash or content-addressed image required.
Counterexample: Interpreter is pinned by version string but the actual binary is replaced via a path that survives the PYTHONPATH disable (e.g., a setuid wrapper or a container entrypoint that is not hashed).
Attack sequence: (1) Replace /usr/bin/python3 with a wrapper that loads a malicious sitecustomize from a path not covered by the disable list; (2) the “hash bytes actually loaded” check hashes the wrapper, not the payload it subsequently execs.
Acceptance test: Full process-tree hash from the entrypoint through every exec; any .so, .pth, or sitecustomize that appears in /proc/<pid>/maps after start must match a pin. Model snapshot id must be bound into the CAPTURED meta before the provider call returns.
Residuals: Provider-side model alias drift is still possible if the snapshot id is recorded after the call; TOCTOU between hash and exec remains.

### A10 — Provider-usage reconciliation as provenance control
**UNRESOLVED for the strong claim; correctly limited for the weak claim.**
Evidence: Dedicated key + reconcile provider count/usage against PENDING; residual explicitly stated when this cannot be done.
Counterexample: Provider returns a request-id and usage that match the PENDING count, but the bytes were generated by a different model or by a cached/stale completion.
Attack sequence: Use a provider feature (or a compromised provider key) that replays a previous completion under a fresh request-id; usage numbers match; raw bytes are “unmodified since capture” but were never produced by the pinned model for this run.
Acceptance test: Provider reconciliation must include a cryptographic binding (e.g., provider-signed receipt containing the request-id, model snapshot, and hash of the completion) that is stored in the CAPTURED meta and checked by the verifier. Absent that receipt, every report must carry the exact residual sentence from A10.
Residuals: The design correctly refuses to claim “provider generated these bytes” without the reconciliation, but many readers will still treat a SEALED record as provider-provenance. The residual must be machine-readable and mandatory in every claim.

### Required list (nonce/timebound, P3 adversarial tests, refusal semantics, capability matrix, etc.)
**PARTIALLY.**
Nonce/timebound separation is stated; expiry not enforced on runner clock is good.
Counterexample: Nonce consumption is “witness-checked or dropped.” Dropping the nonce removes the only replay protection for the authorization window.
Attack sequence: Capture a valid trust-root + nonce during the window, drop the nonce check, replay the same authorization after the window by forging local timestamps.
Acceptance test: Nonce must be single-use and witnessed in an append-only external log before any PENDING; dropping it is forbidden.
Refusal semantics are improved (recovery is idempotent, failed integrity writes nothing), but the original truncated sentences are still visible in the supplied text, indicating the document itself is not yet clean.

### P3 guarantee — exact limits
The design now correctly says detection is by the independent verifier, not by the in-process guard.
Unsupported stronger claim that still appears: “A P3 adversary cannot produce a valid, SEALED report without detection.”
This is false for any P3b that can (a) withhold checkpoint publishes (A3), (b) share code with the verifier (A2), or (c) fabricate bytes that satisfy the chain but were never sent to the provider (A10). The guarantee holds only against a P3 that has evidence-dir write, lacks checkpoint-publish withholding, lacks shared-code influence on the verifier, and is subject to provider reconciliation.

### Overall verdict
**AMEND**

The three most dangerous residual holes:
1. Checkpoint withholding + suffix fabrication after the last published tail (A3) — allows a P3b to present a count-matching but curated store.
2. Verifier/store code sharing or load-path substitution (A2 + A9) — collapses the independent detection claim.
3. Provider provenance gap (A10) — SEALED records can be authenticated as unmodified since capture while being entirely synthetic.

Gating acceptance tests (must all pass before any implementation approval):
- Hostile launch-environment matrix for A1.
- Fault-injection truncation + fabricated suffix with withheld publish for A3.
- Fully differential verifier implementation for A2.
- Provider-signed receipt binding or mandatory machine-readable residual for A10.
- Process-tree + maps pin verification for A9.

Unsupported guarantee: Any statement that a P3 adversary “cannot produce a valid SEALED report without detection” without the three qualifications above. The design must either add the missing mechanical controls or narrow the P3 claim to the precise capability matrix that the current mechanisms actually cover.