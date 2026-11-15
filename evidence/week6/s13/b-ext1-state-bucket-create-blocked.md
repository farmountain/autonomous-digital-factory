# B-EXT-1 — State-bucket CREATE attempt: BLOCKED by server AccountDisable (evidence)

2026-11-15. GO scope: "CREATE STATE BUCKETS ONLY: adf-iam-state and adf-tf-state.
No IAM changes, no Bootstrap Apply, no infrastructure resources." (owner imperative
`go`). Attempted exactly the two bucket creates under the BWS-injected
adf-bootstrap-admin identity via the TOS S3-compatible endpoint
(https://tos-s3-ap-southeast-1.bytepluses.com, SigV4 signed).

## Result (server-observed, deterministic)
  adf-iam-state: PUT /  -> HTTP 403 Code=AccountDisable
  adf-tf-state:  PUT /  -> HTTP 403 Code=AccountDisable

Neither bucket was created. The denial is NOT a missing-Action error; it is the
byteplus Error Code `AccountDisable`, meaning the account (or the identity's
TOS provisioning state) currently denies bucket creation with a
disabled/not-enabled-for-provisioning status. This is a server-side gate that
cannot be worked around by the caller.

## Context that ruled out other explanations
- Prior read-only probes under the same identity: TOS S3 ListBuckets -> HTTP 403
  AccessDenied (consistent with the verified attached policies: bootstrap has
  iam:*, self-key management, network-admin; NO tos:CreateBucket).
- byteplus CLI (`bp`) has NO `tos` service command; TOS is reached only over the
  S3-compatible endpoint, which is what this attempt used.
- The AccountDisable code specifically indicates the account is disabled for
  this use, distinct from AccessDenied (missing permission).

## Consequences for the execution plan
- The GO "create state buckets" cannot be executed by adf-bootstrap-admin in its
  current server state.
- No bucket exists; state backend readiness (adf-iam-state/adf-tf-state) remains
  blocked until the account's state allows bucket creation.
- This does NOT roll back or alter anything: no IAM, no apply, no infra, zero
  spend occurred.

## Candidate resolutions (owner decision; none executed)
1. Confirm/adjust the BytePlus account state so the bootstrap identity (or a
   dedicated TOS-capable executor) can create buckets — likely a console/account
   action by the owner; then re-run the create GO.
2. If the intended executor is a different TOS-enabled identity, route the create
   through it (also requires the owner to identify/provide it).
3. Owner may choose a different state mechanism entirely (e.g. if TOS bucket
   provisioning is unavailable, revisit the backend choice per the readiness
   spec Section 3) — a design decision that would need the design GO.
Nothing was created; no charges; evidence preserved.
