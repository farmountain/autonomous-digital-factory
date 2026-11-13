# BytePlus Terraform provider coverage — B-EXT-1 (verified against schemas)

This records the ACTUAL Terraform-manageable surface for BytePlus, derived from
the provider schemas (`terraform providers schema -json`), not from marketing.
Two providers were inspected:

- `byteplus-sdk/byteplus` v0.0.25 — legacy IaaS provider (193 resources).
  NOTE: its own registry doc says "The current provider is no longer being
  maintained. We recommend that you use the bytepluscc instead."
- `byteplus-sdk/bytepluscc` v0.0.1 — Cloud Control provider (3 resources only).

## What Terraform manages here (B-EXT-1 profile)

| Component | Terraform resource | Managed? |
|-----------|--------------------|----------|
| VPC | `byteplus_vpc` | YES |
| Subnet | `byteplus_subnet` | YES |
| Security group + rule | `byteplus_security_group` / `_rule` | YES |
| ECS witness instance | `byteplus_ecs_instance` | YES (schema-validated) |
| ECS image lookup | `byteplus_images` (data source) | YES (name_regex) |
| TOS buckets | `byteplus_tos_bucket` | YES |
| TOS encryption | `byteplus_tos_bucket_encryption` | YES (rule/AES256) |
| IAM user/policy/attach | `byteplus_iam_user`, `_policy`, `_user_policy_attachment` | YES |
| NAT / EIP / CLB | present in provider | available but NOT used for minimal pilot |

## UNSUPPORTED by Terraform — explicit API/SDK adapter required (verified)

These are the operations that CANNOT be created/configured via Terraform with
the current providers, and therefore MUST use an explicit API/SDK adapter (never
hidden manual console configuration). This is what the architecture rule
"unsupported -> explicit adapter" refers to:

1. **KMS asymmetric key creation (K1..K4).** The legacy byteplus provider has
   ZERO `byteplus_kms_*` resources; bytepluscc has none either. The four
   SIGN_VERIFY keys (witness, authorization, sealing, verifier anchor) are
   created and exercised via the BytePlus KMS Open API (AsymmetricSign /
   AsymmetricVerify) by a deployment script OUTSIDE Terraform. terraform/ declares
   only a `kms_adapter.tf` contract (locals + output), never a KMS resource, so
   nobody can later claim Terraform manages it.

2. **WORM retention on TOS buckets.** There is no dedicated WORM/retention
   Terraform resource in either provider (verified: no `*_retention*` /
   `*_lock*` resource). The TOS retention / object-lock policy is set via the
   TOS retention API and validated at B-EXT-1 deployment acceptance. Bucket
   creation/encryption are Terraform-managed; immutability is the adapter's job.

3. **Audit-log export to a separate destination.** No Terraform resource declares
   cross-destination audit export; the Torch Log / access-log analysis and its
   export to a SEPARATELY controlled destination are configured via the
   TOS log-analysis API path (adapter) and tested at acceptance.

This is an affirmative finding, not a shortfall: it is precisely the cases your
criteria require to be explicit adapters rather than hidden manual config.

## Provider usage decision

- The B-EXT-1 profile pins BOTH providers (`byteplus` for IaaS/TOS/IAM surface,
  `bytepluscc` reserved for the Cloud Control future path) in providers.tf.
- The legacy byteplus provider is UNMAINTAINED upstream; this is a recorded risk.
  The bytepluscc path (3 resources today) is the forward direction; the profile
  keeps a single interface so the adapter can migrate components to bytepluscc
  as its coverage grows without restructuring.

## Validation

`bash scripts/validate_terraform.sh` (offline) asserts:
- fmt + validate pass against the pinned providers,
- no secrets in tracked source,
- provider versions pinned in .terraform.lock.hcl,
- evidence buckets isolated from state backend.
