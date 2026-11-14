# B-EXT-1 — read-only Terraform PLAN result (live BytePlus, Johor)

2026-11-14. GO: "plan ===> go" (separate GO; authorizes plan only — NOT apply,
resource creation, or spend). Executed against a scratch COPY of terraform/
under BWS-injected NEW adf-bootstrap-admin credentials. Read-only: no state
file created in the repo, no resources created, no spend. Credential values
never printed.

## Execution
- Identity: BWS-injected NEW key (the one verified live via STS as
  adf-bootstrap-admin, account 3000531536, after the old-key disable).
- Inputs: shared_egress_cidr=179.239.25.141/32 (shared A+B NAT egress),
  account_id=3000531536. region=ap-southeast-1, project=adf-bext1, image
  adf-witness-image, type ecs.g1.large, 5 WORM buckets — defaults.
- Providers installed from pinned lock: byteplus v0.0.25 (self-signed, key ID
  1AECA3A744DF4697), bytepluscc v0.0.1 (self-signed, key ID 4F1E07FEFE969465).
- terraform init: rc=0. terraform plan: rc=1 (plan computed, then failed on
  image data source).

## Resource inventory (Plan: 23 to add, 0 to change, 0 to destroy)
  byteplus_iam_policy.op_deploy / .verifier / .witness_publish_only (3)
  byteplus_iam_user.op_deploy / .verifier / .witness_service (3)
  byteplus_iam_user_policy_attachment.op_deploy / .verifier / .witness_service (3)
  byteplus_security_group.witness_svc (1)
  byteplus_security_group_rule.https_ingress_shared_egress (1)   <- redesigned SG
  byteplus_subnet.witness_svc (1)
  byteplus_tos_bucket.evidence[...] x5 (raw-evidence, witness-events,
    sealed-results, audit-logs, recovery)
  byteplus_tos_bucket_encryption.evidence[...] x5
  byteplus_vpc.b_ext_1 (1)
  data.byteplus_images.witness (1, data source)       [the failing element]
  TOTAL: 23 to add, 0 to change, 0 to destroy.

## Outcome / findings

1. RESOURCE INVENTORY CONFIRMED — 23 resources, exactly matching the
   authorization package profile. SG is the redesigned single shared-egress
   rule (no fake A/B separation).

2. IAM ATTACHMENT BLOCKAGE (UNVERIFIED -> BLOCKED):
   Error: AccessDenied: User is not authorized to perform: ecs:DescribeImages
   on resource: []    (at data.byteplus_images.witness)
   The bootstrap executor `adf-bootstrap-admin` (reported IAMFullAccess) was
   DENIED the image data-source read (`ecs:DescribeImages`) by BytePlus.
   Consequences:
   - The ECS image (adf-witness-image) CANNOT be resolved, so the
     byteplus_ecs_instance.witness_service resource is NOT in the plan (the
     failing data source halts the plan graph).
   - IAM change semantics (does an IAMFullAccess bootstrap user really hold
     DescribeImages?) must be confirmed in the BytePlus console. The denial is
     server-observed, not inferred.
   - This is the "image resolution" item of the plan work package: NOT PASS.

3. Plan success is NOT B-EXT-1 PASS. The plan FAILED (rc=1). Even a green plan
   would not establish external trust; the failure here is a concrete blocker.

## Boundaries preserved
- No apply, no resource creation, no credentials written, no spend.
- Plan ran in scratch copy; the repo working tree is untouched (no tfstate).
- owner's shared-egress SG model is what was planned (honest, no fake A/B).

## State after GO request (this series)
- Offline schema validation: ACCEPTED (e9ba934).
- SG trust-model redesign: committed + CI green (5d550bb).
- Read-only plan: EXECUTED above — resource inventory confirmed, image
  resolution BLOCKED by ecs:DescribeImages AccessDenied.
- apply / provisioning / spend: NOT AUTHORIZED.
