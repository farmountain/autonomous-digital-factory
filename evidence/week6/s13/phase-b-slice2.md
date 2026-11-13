# Phase B — slices 2A + 2B record: provider receipts + immutable runtime

Commit: df65b98 · scope: local, offline, synthetic-only. Docs + code:
CAPTURED-meta receipt binding with INDEPENDENT A10 verification (2A) and the
content-addressed image as the PRIMARY runtime with supplementary maps/sitecustomize
detection (2B).

Normative referents: evidence/week6/s13/r3-architecture-v3.1.md V3.1-3 (2A) and
V3.1-4 (2B); Grok gating tests 3 and 4.

## Slice 2A — provider-signed execution receipts in CAPTURED meta (V3.1-3 / A10)

Phase A supplied the signing MECHANISM (src/adf/governance/provider_receipt.py:
issue/verify/bindings_match) but it was not on the hot path: nothing stored a
receipt in CAPTURED meta, no code independently reconstructed and checked it, and
the claims gate (claims_gate.py) trusted a caller-passed `provider_receipt: bool`.

Slice 2A closes that gap — new additions to provider_receipt.py:

- captured_meta_with_receipt(): embeds the receipt fields under the
  "provider_receipt" key of the CAPTURED meta dict, so it persists with the row.
- receipt_from_meta(): reconstructs the ProviderReceipt from stored meta; None when
  absent or malformed (never crashes, fails closed).
- independent_verify_captured(meta, raw_bytes, secret) -> ReceiptVerdict: the hot-path
  single call. It does NOT trust the caller or the stored completion_hash: it
  RECOMPUTES sha256(raw_bytes), verifies the signature over that recomputed triple
  (request_id | model_snapshot | recomputed_hash), and returns valid/signature_ok/
  unmodified + reasons. Absent receipt -> PROVIDER_NOT_PRODUCED residual + invalid.

## Slice 2B — content-addressed image as the PRIMARY runtime (V3.1-4)

Phase A supplied ContentImage.load (single-FD O_RDONLY|O_NOFOLLOW hash-or-exec) but
nothing executed a primary runtime from the image nor ran the supplementary
maps/sitecustomize detector.

Slice 2B closes that gap — new additions to runtime_image.py:

- ImmutableRuntime: refuses construction unless the image manifest is pinned in the
  trust root; supplementary_unpinned() scans the runtime root for sitecustomize.py /
  usercustomize.py / wrapper / *.so / *.pth NOT present in the image manifest; run()
  refuses start (SupplementaryContentFound) on any such file, then loads the
  entrypoint through ContentImage.load so the executed bytes are the hashed bytes;
  maps_supplementary() is a SUPPLEMENTARY /proc/maps detector that never aborts on
  its own.

## Separation of authority (unchanged from Phase B ledger)

- Slices 2A/2B exercise the enforcement MECHANICS offline with synthetic provider
  secrets, synthetic raw bytes and local content-addressed images. They do NOT
  deploy a real provider signing key, a real independent trust domain or a
  deployment-grade image pipeline.
- Live planner execution, candidate adoption, production policy modification:
  NOT AUTHORIZED. Autonomous-learning claims: NOT DEMONSTRATED.
- Slice 2A establishes how to INDEPENDENTLY authenticate what the model provider
  claims to have executed; Slice 2B how to independently establish what software
  environment executed it. Neither alone establishes operational trustworthiness.

## Three-state gates

| Gate | State | Command |
|---|---|---|
| Artifact implemented | PASS | files below present with content |
| Component verified | PASS | `.venv/bin/python -m pytest tests/test_phase_b_slices_2.py -q` -> 15 passed |
| Runtime (live/deploy) verified | NOT TESTED | not run; offline slice, no deploy authorized |

## Acceptance criteria (normative) — offline satisfaction

1. (Grok #3 / V3.1-3) Fully chain-consistent store with no valid A10 receipt fails
   closed and cannot yield a confirmatory claim -> `test_missing_receipt_fails_
   closed_with_residual`, `test_caller_boolean_is_not_trusted_by_the_claims_gate`.
2. Forged / tampered-bytes / recomputed-hash paths fail -> `test_tampered_raw_bytes_
   fail_through_recomputed_hash`, `test_forged_signature_fails_over_recomputed_triple`.
3. Valid receipt passes independently of the issuer -> `test_independent_verify_
   accepts_valid_receipt`.
4. (Grok #4 / V3.1-4) Unpinned image manifest refuses runtime start -> `test_
   unpinned_image_manifest_refuses_runtime_start`.
5. Unexpected .so / sitecustomize / wrapper refuse start as primary control ->
   `test_supplementary_sitecustomize_not_pinned_refuses_start`, `test_supplementary_
   native_library_not_pinned_refuses_start`.
6. Executed bytes == hashed bytes (hash/exec closure) -> `test_immutable_runtime_
   executes_pinned_entrypoint`, `test_tampered_entrypoint_mutated_between_manifest_
   and_run_aborts`.
7. maps check is supplementary, never the primary control -> `test_maps_check_is_
   supplementary_not_primary`, `test_maps_supplementary_handles_unreadable_proc`.
