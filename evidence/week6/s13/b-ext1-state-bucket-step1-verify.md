# B-EXT-1 — State-bucket Step 1 read-only verification (post Plan-B create)

2026-11-16. Owner created adf-iam-state + adf-tf-state in the BytePlus console
(Plan B). Step 1 = read-only verification under the BWS-injected
adf-bootstrap-admin identity, TOS S3-compatible endpoint. No create/delete, no
IAM change, no backend init, no plan/apply, no resource creation, zero spend.

## Existence: CONFIRMED (server-observed transition)
Same identity, same endpoint (virtual-host head).
| bucket | pre-create | post-create | reading |
|---|---|---|---|
| adf-iam-state | HeadBucket HTTP 404 NoSuchBucket | HeadBucket HTTP 403 AccessDenied | 404 absent -> 403 present-but-no-read-perm |
| adf-tf-state  | HeadBucket HTTP 404 NoSuchBucket | HeadBucket HTTP 403 AccessDenied | same |

TOS with a valid signature returns 404 NoSuchBucket for an absent bucket and 403
AccessDenied for an existing bucket that the caller cannot read. The 404->403
transition for the identical request is the server's own statement that the
bucket now exists.

## Config reads (location/versioning/encryption/policy/acl): AccessDenied (expected)
With the S3 subresource canonical form corrected (`?versioning=`, `?encryption=`,
`?location=`, `?policy=` — a bare token yields SignatureDoesNotMatch on an
existing bucket), all GetBucket* config calls under bootstrap return HTTP 403
Code=AccessDenied.

INTERPRETATION (isolation as designed, not a fault): adf-bootstrap-admin is
intentionally NOT a TOS reader. Plan B had the OWNER create the buckets; the
bootstrap identity keeps IAM-bootstrap-only scope and has no tos:* policy. Its
inability to read bucket config is the desired state-custody isolation boundary.
This is evidence the boundary holds (a would-be reader gets denied), recorded as
such — it is NOT proof of the buckets' config values.

## What this Step 1 does / does NOT establish
ESTABLISHED: both buckets exist; bootstrap has no TOS read; boundary holds.
NOT ESTABLISHED (needs an owner-console read or a TOS-authorized identity):
versioning=Enabled, server-side encryption enabled, private ACL/policy, public
access disabled, no Object Lock/WORM — the exact config values.

The bootstrap identity cannot read these by design; independent confirmation
belongs to an explicitly-authorized TOS-capable verification identity or the
owner console, NOT to a widened bootstrap.

## Boundaries preserved
Output only existence + isolation evidence; no config claim beyond what the
server returned. Backend Readiness NOT passed; Bootstrap Apply NOT authorized;
Infrastructure NOT authorized.

## Follow-up needed before backend work can proceed
1. Owner confirms (or a dedicated TOS-capable verification identity reads) the
   two buckets' config values.
2. Independent backend access identity + policy per state bucket (never widen
   bootstrap to a general TOS manager).
3. Terraform >=1.11 upgrade decision, then backend init + real lockfile
   concurrency tests (AS-4 else INCONCLUSIVE), Root A/B cross-read probes.
4. Re-verify Bootstrap Plan 9 to add / 0 / 0.
