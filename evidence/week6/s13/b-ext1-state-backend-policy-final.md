# B-EXT-1 — Final state-backend policies (CONFIRMED Actions/TRNs, static review) + attach planning

2026-11-16. Part of CONDITIONAL GO (existing-identity state-backend IAM auth).
All Action / TRN strings below are taken from BytePlus official docs, NOT
assumed from AWS:
- IAM policy syntax (docs.byteplus.com/en/docs/IAM/what-is-the-policy-syntax):
  Action = `{service}:{action}`; Resource = TRN `trn:{service}:{region}:{account}:{resourceType}/{id}`.
- TOS IAM policy examples (docs.byteplus.com/en/docs/tos/access-control-iam-policy)
  use actions `tos:ListBucket`, `tos:Get*`, `tos:Put*`, `tos:Head*`,
  `tos:Delete*` and resources `trn:tos:::bucketname` (bucket) and
  `trn:tos:::bucketname/file/*` (object path). We follow exactly these forms.

## ⚠ CONDITIONARLITY (the owner's stop-if-unknown rule)
A BytePlus TOS **prefix condition key** for scoping `tos:ListBucket` to a path
is NOT documented in the references I could confirm. Per the owner's rule
("若官方文档无法确认某项 Action/TRN/Condition，立即停止该项 IAM 修改并报告，不得猜测"),
I do NOT invent one. ListBucket is scoped to the full bucket resource (the
official form). This is acceptable for isolation here because each state bucket
is DEDICATED to exactly one root (adf-iam-state holds ONLY iam-bootstrap/*;
adf-tf-state holds ONLY infrastructure/*), so listing the bucket does not
expose the other root's state. Object-level read/write is additionally scoped
to the root's own key prefix. I record this substitution explicitly rather
than claim a non-confirmed prefix condition.

## FINAL POLICY — Root A (attach to adf-bootstrap-admin, state adf-iam-state)
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["tos:ListBucket"],
      "Resource": ["trn:tos:::adf-iam-state"]
    },
    {
      "Effect": "Allow",
      "Action": ["tos:Get*", "tos:Put*", "tos:Head*"],
      "Resource": ["trn:tos:::adf-iam-state/iam-bootstrap/*"]
    },
    {
      "Effect": "Allow",
      "Action": ["tos:Get*", "tos:Put*", "tos:Delete*"],
      "Resource": ["trn:tos:::adf-iam-state/iam-bootstrap/*.tflock"]
    }
  ]
}
```
Note: `tos:Delete*` is confined to `.tflock` (needed to release the lock); the
state object itself is not deletable. Get/Put/Head cover the backend's
ListObjectsV2 (Get prefix query requirement is via ListBucket), HeadObject,
GetObject, PutObject on its own prefix.

## FINAL POLICY — Root B (attach to adf-op-deploy, state adf-tf-state)
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["tos:ListBucket"],
      "Resource": ["trn:tos:::adf-tf-state"]
    },
    {
      "Effect": "Allow",
      "Action": ["tos:Get*", "tos:Put*", "tos:Head*"],
      "Resource": ["trn:tos:::adf-tf-state/infrastructure/*"]
    },
    {
      "Effect": "Allow",
      "Action": ["tos:Get*", "tos:Put*", "tos:Delete*"],
      "Resource": ["trn:tos:::adf-tf-state/infrastructure/*.tflock"]
    }
  ]
}
```

## Static security review (must hold before any attach)
- No bucket create/delete/policy action anywhere (no tos:CreateBucket/DeleteBucket
  /PutBucketPolicy/GetBucketPolicy/SetBucketPolicy) => cannot create/delete/modify
  bucket or policy object-lock/retention. Object actions are object-resource
  scoped only.
- Cross-state: Root A's resource set touches ONLY adf-iam-state; Root B's only
  adf-tf-state. Bootstrap has NO resource on adf-tf-state; op_deploy has NO
  resource on adf-iam-state. => mutual isolation by construction.
- op_deploy grants NO iam:* (no IAM actions in the policy) => op_deploy stays
  IAM-administration-free.
- bootstrap already holds IAMFullAccess; this policy only ADDS state access; it
  does not change bootstrap's IAM authority (honest caveat already documented).
- No `Principal` (identity-based policy), no `Condition` invented.

## ATTACH PLANNING / OPAQUE BLOCKER (honesty)
- Root A: adf-bootstrap-admin EXISTS (authenticated via STS), so its policy can
  be attached now (within this GO), then AS-1/AS-3/AS-4/AS-5 on Root A tested.
- Root B: adf-op-deploy does NOT yet exist — it is one of the 9 resources created
  by the NOT-yet-authorized Bootstrap Apply. Therefore Root B's policy CANNOT be
  attached yet; AS-2 (Root B read/update its state) and the Root B half of
  AS-3/AS-4 cannot be executed until Bootstrap Apply (separate GO). This is a
  plan ordering fact, not a policy defect. Root B's policy is finalized and
  staged; attach + test is gated on op_deploy's existence.
- When Bootstrap Apply later creates op_deploy, its state policy must be
  attached in the SAME apply/authorized step (or immediately after) BEFORE
  Root B can use the backend.

## Decision needed from owner (if proceeding to attach)
1. Approve Root A policy attach to bootstrap now (in-scope), then I run Root A
   tests; AND/OR
2. Confirm how the policy object + attachment should be created: via bootstrap's
   IAMFullAccess using the byteplus IAM API (finest, I have the bws-injected
   bootstrap key), or in the owner console. No IAM change happens until the
   owner picks a path.
