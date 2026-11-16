# B-EXT-1 — Bounded diagnosis: `403 InvalidPathAccess` root cause resolved

2026-11-16. Owner-requested one bounded diagnostic of the live Terraform
s3-backend error. Result: the `InvalidPathAccess` is a PATH-STYLE
incompatibility, NOT an IAM authorization failure. Resolved in config. A
secondary genuine IAM gap (HeadObject Forbidden) is what the scoped per-root
state policy must clear — that is the proposed, un-applied IAM change.

## Method (side-by-side direct probes, same bucket, same identity, READ-ONLY)
Against adf-iam-state under BWS-injected bootstrap, SigV4-signed:
```
PATH   ListObjectsV2 (env:/)        -> HTTP 403 InvalidPathAccess "Forbidden path to access server."
PATH   ListObjectsV2 (no prefix)    -> HTTP 403 InvalidPathAccess "Forbidden path to access server."
PATH   HeadBucket                   -> HTTP 403
VHOST  ListObjectsV2 (env:/)        -> HTTP 403 AccessDenied "Access Denied"
VHOST  ListObjectsV2 (no prefix)    -> HTTP 403 AccessDenied "Access Denied"
VHOST  HeadBucket                   -> HTTP 403
```
Path-style is rejected unconditionally (with and without prefix); virtual-host
style reaches the bucket and yields a plain authorization `AccessDenied`. So
the path-style form is what Terraform was producing (force_path_style=true),
which TOS refuses regardless of IAM permission/prefix.

## Fixes (config, in-scope for readiness; validated offline)
1. `endpoint = "..."` (deprecated) / `endpoint { s3 = ... }` (wrong block form)
   -> the correct current form `endpoints = { s3 = "https://tos-s3-ap-southeast-1.bytepluses.com" }`.
   (HashiCorp s3 backend schema: `endpoints` argument containing `s3`; both prior
   forms broke init.)
2. `force_path_style = true` -> `false`. force_path_style=false makes Terraform
   use virtual-host addressing, which TOS supports (returns AccessDenied, not
   InvalidPathAccess). Verified live: with these two, init now reports
   "Successfully configured the backend \"s3\"!" and advances to state refresh.
3. Offline: terraform fmt --check OK both roots; terraform validate
   "Success! The configuration is valid." (scratch copy, -backend=false), TF
   1.14.9.

## Live init after fix (server-observed)
```
iam-bootstrap: Successfully configured the backend "s3"!
   Error refreshing state: HeadObject "iam-bootstrap/terraform.tfstate" in
   adf-iam-state: 403 api error Forbidden   (RequestID 9d2107fae86f66...)
infrastructure: Successfully configured the backend "s3"!
   Error refreshing state: HeadObject "infrastructure/terraform.tfstate" in
   adf-tf-state: 403 api error Forbidden     (RequestID 83a007fae870d2...)
```
The remaining error is now plain IAM `Forbidden` on HeadObject/GetObject of the
state key — bootstrap has no tos object access. THIS is the layer a scoped,
per-root state policy addresses. NOT path-style, NOT bucket policy, NOT
workspace-discovery rejection.

## Classification (owner's four hypotheses)
1. IAM authorization failure: partially — initial error was NOT IAM (was
   path-style); AFTER the fix the residual failure IS IAM (Forbidden) => the
   scoped policy is the correct remaining fix.
2. TOS bucket-policy / prefix restriction: NOT the cause (both path and perms
   vary independently of prefix; no bucket-policy refusal observed).
3. S3-compatible endpoint/path-style incompatibility: YES — this was the root
   cause of InvalidPathAccess; resolved via virtual-host.
4. TF workspace-discovery (ListObjectsV2 env:/) rejected by TOS: NOT the cause
   — with virtual-host the ListObjectsV2 itself returns AccessDenied (reachable),
   not a protocol error; init progressed past discovery to HeadObject.

## Deliverables for owner approval (IAM change NOT executed)
Exact proposed policy JSON, resource scopes, expected backend API ops, positive
+ negative tests, and cost/ops impact are in the companion acceptance proposal
(b-ext1-state-backend-policy-proposal.md). No IAM change made, no new identity,
no bucket create/delete/policy change, no spawn, zero spend.

## Status
Config portion of readiness advanced (parses, backend configured, real init
reaches the intended IAM layer). Backend Readiness still NOT passed: live
state-rw requires the proposed scoped policy, then lock concurrency / cross-read
/ 9-plan re-check can complete.
