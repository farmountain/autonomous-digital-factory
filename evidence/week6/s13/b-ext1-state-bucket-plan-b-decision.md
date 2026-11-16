# B-EXT-1 — State-bucket creation path: OWNER decided Plan B (console create)

2026-11-16. Owner decision after TOS activation was confirmed read-only
(ListBuckets/HeadBucket under bootstrap id: AccountDisable gone; plain
AccessDenied on ListBuckets because bootstrap has no tos:*; HeadBucket -> 404,
buckets absent).

## Decision (owner, verbatim intent)
Plan B: OWNER creates the two state buckets in the BytePlus console, avoiding a
global bucket-create grant on adf-bootstrap-admin. Plan A (resource-scoped
tos:CreateBucket on exact bucket TRNs) NOT approved because BytePlus's IAM
example for CreateBucket uses Resource trn:tos:::* (any bucket name), so a
strict two-bucket resource authorization cannot be claimed without running an
unverified policy — Plan A currently cannot be labeled a true two-bucket grant.

## Creation boundary (owner spec, to be followed by the console action)
| item            | value                                                        |
|-----------------|--------------------------------------------------------------|
| Bucket names    | adf-iam-state, adf-tf-state                                  |
| Region          | ap-southeast-1                                               |
| ACL / Policy    | Private                                                      |
| Versioning      | Enabled                                                      |
| Encryption      | server-side encryption enabled                               |
| Public access   | disabled                                                     |
| Object Lock/WORM| NOT enabled on Terraform state buckets (would block state updates) |
| Other resources | NONE                                                         |

Rationale for NOT enabling WORM here: Terraform state must be updated normally;
the witness-evidence WORM retention policy must not be applied to Terraform state.

## Post-create work (still separate; nothing authorized yet)
1. Hermes read-only verify: existence, region, versioning, encryption, access
   settings of both buckets.
2. Design independent backend access identity + permissions for the two state
   buckets; do NOT turn adf-bootstrap-admin into a general TOS manager.
3. Verify Terraform 1.11+ lockfile concurrent-lock behavior.
4. Verify Root A and Root B cannot read each other's state.
5. Re-verify Bootstrap Plan is still 9 to add / 0 change / 0 destroy.

## Boundaries preserved
Plan B resolves ONLY the bucket-creation permission question. Backend Readiness
is NOT passed, Bootstrap Apply still requires an independent GO. Hermes is
authorized to do NOTHING beyond waiting for the owner's bucket create and then
performing the read-only verification above. No bucket created by Hermes, no
IAM change, no apply, no spend.
