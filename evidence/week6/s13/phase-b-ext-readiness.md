# B-EXT-1 Deployment Readiness Review — offline verdict

Scope authorized by GO "go" (session 2026-11-13): the offline B-EXT-1 Deployment
Readiness Review, concentrating on the three API adapters (KMS, WORM, audit) and
Terraform state isolation, plus the reviewer's required cost and security items.
Offline only — no cloud account, resource, credential, apply or spend.

Base: Terraform T0 dde9901 (provisionally accepted); BytePlus Stage-0 9f616dd.
Adapter package: src/adf/integration/adapters/ (base, kms, worm, audit) +
tests/test_adapters.py; state-isolation model: tests/test_tf_state_isolation.py.
Cost: terraform/COST_RECONCILIATION.md.

## The premise this review proves

BytePlus KMS asymmetric keys, WORM retention and audit export are NOT
Terraform-manageable (verified in PROVIDER_COVERAGE.md). The reviewer required
that these be FIRST-CLASS, VERSIONED infrastructure components—not invisible
post-Terraform scripts. This review delivers exactly that: each adapter exposes
desired state, current-state inspection, idempotent create/update, explicit
deletion restrictions, retry/error bounding, an audit trail, and independent
post-operation verification. The offline suite proves the CONTRACT against fake
providers that emulate the BytePlus APIs, so the readiness claim does not wait
for a real cloud account.

## Readiness items — expected evidence and result (all offline, real test output)

| Item | Evidence (named test / gate) | Result |
|---|---|---|
| Adapter contract (desired/current/apply/verify/delete-guard/retry/audit) | adapters/base.py Operation + adapter methods | Implemented |
| KMS: create + independent sign/verify | test_kms_create_and_independent_sign_verify_roundtrip | PASS |
| KMS: idempotency (no re-roll) | test_kms_apply_is_idempotent | PASS |
| KMS: refuse re-roll on spec change | test_kms_refuses_to_reroll_existing_key_with_different_spec | PASS |
| KMS: delete requires consent token | test_kms_delete_requires_consent_token | PASS |
| KMS: K1/K4 key-custody isolation | test_kms_verifier_anchor_isolation_invariant | PASS |
| KMS: error/retry boundary | test_adapter_errors_carry_retry_boundary_message | PASS |
| WORM: apply + idempotency | test_worm_apply_retention_and_idempotency | PASS |
| WORM: never weaken/shorten retention | test_worm_never_weakens_existing_retention | PASS |
| WORM: deletion resistance + retained object | test_worm_deletion_resistance_and_retained_object | PASS |
| Audit: export coverage + verification | test_audit_export_coverage_and_verification | PASS |
| Audit: tamper-evident | test_audit_tamper_is_detected | PASS |
| Terraform state: bucket != evidence | test_state_bucket_is_not_an_evidence_bucket | PASS |
| State: versioned (no overwrite) | test_state_write_is_versioned_not_overwritten | PASS |
| State: concurrency lock blocks 2nd writer | test_state_concurrency_lock_blocks_second_writer | PASS |
| State: recovery drops corrupted tail | test_state_recovery_drops_corrupted_tail | PASS |
| State: credentials separate from evidence | test_state_credentials_are_separate_from_evidence | PASS |
| Cost: resource-by-resource <= SGD 50 | COST_RECONCILIATION.md (envelope ~21-41) | PASS (design est.) |
| Terraform infra: validated plan + inventory | scripts/validate_terraform.sh (fmt/validate/no-secret/pin/isolation) | PASS |

Full repo suite: 1085 passed; coverage 97.07% (gate >= 90%); ruff clean.

## Readiness verdict

READY — for the offline readiness stage of B-EXT-1. Every reviewer-required
evidence item is exercised by a named test or gate and PASSES. No safety-critical
operation is silently Terraform-managed: the three unsupported ops are proven
first-class adapters with the no-weaken/delete-guard/tamper-evident/verify
invariants.

This is NOT a B-EXT-1 deployment or operational assurance PASS: the adapters run
against offline fakes; real cloud behavior (KMS metadata, WORM privileged-deletion
semantics, audit export) is validated only at provisioning under B-EXT-1 deployment
acceptance, which requires its own GO.

## Residuals (offline, must be validated at provisioning, not before)

- Exact TOS per-GB/request/egress rates and exact ECS instance rate (only KMS
  pricing is officially confirmed).
- Business-account eligibility confirmation for BytePlus (Stage-0 open item).
- Real KMS API: confirm AsymmetricSign/AsymmetricVerify argument shape, protection
  level (HSM "to be released"), and key-policy enforcement of the K1/K4 separation.
- Real WORM API: confirm privileged-deletion behavior and account-level recovery.
- Real audit export: confirm separate-destination export + tamper-resistance.
- State backend on real object storage: confirm locking + versioning + encryption
  behave as the offline model assumes.

## Governance unchanged

- No account, credential, resource, apply, or spend created by this review.
- B-EXT-1 provisioning + operational acceptance: NOT AUTHORIZED — requires its own
  explicit GO.
- B-EXT-2..5: future architecture only. Alibaba/AWS: future adapters (not built).
- Live execution, candidate adoption, production policy modification:
  NOT AUTHORIZED. Autonomous learning: NOT DEMONSTRATED.
