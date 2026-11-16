# B-EXT-1 — State-backend policy proposal (deliverable for owner approval; NOT executed)

2026-11-16. Part of Backend Readiness. Owner strategy: existing identities only,
no new state-backend IAM identities. Mapping:

| Root | execution identity | only permitted state access |
|---|---|---|
| A (iam-bootstrap) | adf-bootstrap-admin | adf-iam-state/iam-bootstrap/* |
| B (infrastructure) | adf-op-deploy | adf-tf-state/infrastructure/* |

Scope limited to actual Terraform s3-backend operations (per HashiCorp s3 backend
permissions): list under the state prefix, get/put the state object, get/put/
delete the lockfile. NO bucket create/delete, NO bucket-policy, NO other-root
state, NO extra IAM for op_deploy.

## Terraform backend operations the policy must enable (HashiCorp-documented)
For default workspace + use_lockfile=true:
- ListBucket (list under the state prefix) — initiation requires ListObjectsV2
- GetObject on the state key — refreshes state
- PutObject on the state key — writes state
- GetObject/PutObject/DeleteObject on the lockfile (key.tflock) — native locking

HashiCorp's exact allowed set (its own s3 backend doc):
```
Allow: s3:ListBucket (bucket, condition s3:prefix = the state path)
Allow: s3:GetObject, s3:PutObject (state key object)
Allow: s3:GetObject, s3:PutObject, s3:DeleteObject (state key .tflock)
```
For a BytePlus/TOS-typed policy, the service prefix is `tos` not `s3`, so the
Action strings are `tos:ListBucket`, `tos:GetObject`, `tos:PutObject`,
`tos:DeleteObject`, and Resource is BytePlus TRN form (`trn:tos:...`).

## ⚠ Verification note (evidence discipline, owner's own rule)
The precise BytePlus-TOS **Action string** (`tos:ListBucket` vs
`tos:ListBucket`/case, and the exact **object-scope TRN syntax** for a
`bucket/key/*` resource) are NOT yet confirmed against the BytePlus IAM console
or its policy reference. The freeze rule applies: an unverified Action does NOT
enter the final policy. This proposal uses the standard S3-compatible spelling
as the candidate, and MUST be confirmed (via the BytePlus IAM policy editor's
insertable action list / official TOS IAM policy doc) before it is applied as
the real-to-attach document.

## Candidate policy JSON (per identity, to confirm before attach)

Root A — attach to adf-bootstrap-admin (state: adf-iam-state/iam-bootstrap/*),
CANDIDATE (Action/TRN to be confirmed) :
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["tos:ListBucket"],
      "Resource": ["trn:tos:::bucket:adf-iam-state"],
      "Condition": { "StringEquals": { "tos:prefix": "iam-bootstrap/" } }
    },
    {
      "Effect": "Allow",
      "Action": ["tos:GetObject", "tos:PutObject"],
      "Resource": ["trn:tos:::object:adf-iam-state/iam-bootstrap/*"]
    },
    {
      "Effect": "Allow",
      "Action": ["tos:GetObject", "tos:PutObject", "tos:DeleteObject"],
      "Resource": ["trn:tos:::object:adf-iam-state/iam-bootstrap/*.tflock"]
    }
  ]
}
```

Root B — attach to adf-op-deploy (state: adf-tf-state/infrastructure/*),
CANDIDATE (symmetric) :
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["tos:ListBucket"],
      "Resource": ["trn:tos:::bucket:adf-tf-state"],
      "Condition": { "StringEquals": { "tos:prefix": "infrastructure/" } }
    },
    {
      "Effect": "Allow",
      "Action": ["tos:GetObject", "tos:PutObject"],
      "Resource": ["trn:tos:::object:adf-tf-state/infrastructure/*"]
    },
    {
      "Effect": "Allow",
      "Action": ["tos:GetObject", "tos:PutObject", "tos:DeleteObject"],
      "Resource": ["trn:tos:::object:adf-tf-state/infrastructure/*.tflock"]
    }
  ]
}
```
The exact TRN category tokens (`bucket:`/`object:` and the ARN seperator syntax)
are PLACEHOLDERS to be confirmed from the BytePlus policy reference. Do not
attach as-is.

## Integrity boundaries preserved by the policy
- Each identity scoped to ONE bucket + its own key prefix only (no cross-read).
- ListBucket restricted by prefix condition to the root's own state path.
- Object actions limited to the root's own key prefix; lockfile keep.
- NO CreateBucket/DeleteBucket/PutBucketPolicy/GetBucketPolicy -> cannot create
  or delete buckets or alter bucket policy.
- op_deploy gains NO iam:* — it stays IAM administration-free.

## Expected positive test (reproducible) once policy is attached
For Root A (bootstrap): `terraform init` in a scratch copy reaches "Initializing
the backend..." then "Successfully configured the backend" with NO error, and
`terraform plan` (read-only, input=false) produces its normal output (9 to add
for bootstrap IAM) — proving Get/Put/List + lockfile ops succeed.

## Expected negative tests (must FAIL closed)
1. op_deploy (or its scoped backend attempt) against adf-iam-state prefix
   iam-bootstrap/* -> AccessDenied (Forbidden).
2. bootstrap against adf-tf-state prefix infrastructure/* -> AccessDenied.
3. Either identity: CreateBucket / DeleteBucket / PutBucketPolicy -> AccessDenied.
4. op_deploy: any iam:* management -> AccessDenied (unchanged design).

## Cost & operational impact
No new cloud resources created by this policy (it only adds object-level access
to already-existing buckets). Estimated incremental cost: ZERO new resources;
only Terraform state I/O (objects already budgeted in state-bucket <2 SGD/mo
COST_RECONCILIATION). Operational impact: enables live init/plan for both roots;
does NOT authorize apply.

## Decision request
Owner approves: (1) confirm/replace the Action/TRN spellings from the BytePlus
policy reference, then (2) separately GO attaching these policies. Hermes will
NOT attach, create, or modify policy until that explicit approval.
