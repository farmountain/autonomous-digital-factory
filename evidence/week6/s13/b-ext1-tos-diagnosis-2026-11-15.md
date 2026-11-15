# B-EXT-1 — TOS Blocker read-only diagnosis (AccountDisable root confirmed)

2026-11-15. READ-ONLY diagnostics; no Activate/Enable TOS, no bucket create/
delete, no identity switch, no IAM change, no apply, no spend. Outcome from a
re-issued, deterministically-denied CreateBucket probe under BWS-injected
adf-bootstrap-admin (value-safe; access key shown only prefix-truncated).

## Decisive server message (captured, both buckets)
```
BUCKET=adf-iam-state TIME=2026-11-15T23:58:47.313432Z REGION=ap-southeast-1
  ACCT=AKAP*** HTTP=403 Code=AccountDisable
  RequestId=8ccf07fa4737f8be6afa4737-ac17b522-1xSk7T-CB-as1-tos-front-azb-5
  HostId=eaqcLOmrxwhsbdOrjBzOdAlljBXIJGWa
  Message=The account does not open tos service.
BUCKET=adf-tf-state TIME=2026-11-15T23:58:47.477619Z REGION=ap-southeast-1
  ACCT=AKAP*** HTTP=403 Code=AccountDisable
  RequestId=86b307fa4737758f6afa4737-b46d723-1xSk7T-CB-as1-tos-front-azc-1
  HostId=crjvClZthHKMhZkwXTFBKrXmIDYpTOud
  Message=The account does not open tos service.
```

## Classification (owner-requested four-way)
| hypothesis | result | evidence |
|---|---|---|
| TOS service NOT activated | **CONFIRMED (root cause)** | Server Message verbatim: "The account does not open tos service." (AccountDisable). BytePlus docs: activating TOS is a first-use prerequisite; once activated it cannot be deactivated. |
| Johor region ap-southeast-1 availability | **LIKELY AVAILABLE** (region present in official region/endpoint doc: tos-s3-ap-southeast-1.bytepluses.com; Flied endpoint resolved HTTP 403 auth-gate, not 404/unknown-region) | official region/endpoint + live probe; a definitive "region open" answer is a console detail. |
| adf-bootstrap-admin has tos:CreateBucket | **ABSENT** (secondary, verified from IAM) | GetPolicy/ListAttachedUserPolicies earlier: bootstrap attached IAMFullAccess(iam:*), AccessKeySelfManageAccess(iam), NetworkAdministrator(vpc/clb/etc+cloudmonitor). NONE include tos:*. |
| AccountDisable = not-open vs account-level other | **TOS-not-open** (server message resolves it; not an IAM-permission shortfall) | Server Message text. |

Bottom line: the account has NOT opened the TOS service. That is the primary
blocker. Even if TOS were activated, the bootstrap identity would ALSO lack
tos:CreateBucket (secondary IAM gap). Both must be true for the create to work;
neither is satisfied today.

## Required for support / next step (owner decision; nothing performed)
If the owner opens a BytePlus Support ticket about TOS activation:
  Account: ADF (3000531536) — access key prefix AKAP*** (full id/secret never
  disclosed in repo).
  Two CreateBucket attempts, region ap-southeast-1:
    adf-iam-state  RequestId 8ccf07fa-...-ac17b522, HostId eaqcLOmrxwhs...,
                   time 2026-11-15T23:58:47Z, HTTP 403 Code=AccountDisable,
                   Message "The account does not open tos service."
    adf-tf-state   RequestId 86b307fa-...-b46d723, HostId crjvClZthHKMh...,
                   time 2026-11-15T23:58:47Z, HTTP 403 Code=AccountDisable,
                   Message "The account does not open tos service."

## Owner decision gates (per instruction; NOT executed by this diagnosis)
- TOS not activated (now confirmed) -> OWNER decides whether to Activate TOS
  (activation is IRREVERSIBLE; an account-level decision, not a Terraform
  readiness side-effect).
- If/when activated, the SECONDARY gap (bootstrap lacks tos:CreateBucket) must
  be resolved via a SEPARATE authorization — NOT by silently widening bootstrap.
- create-buckets GO is re-executable only after both are satisfied; backend
  readiness and Bootstrap Apply remain NOT AUTHORIZED.

## Boundaries honored
No Activate, no bucket create/delete, no identity switch, no IAM write, no
apply, zero spend. Evidence RequestId/HostId/time preserved above.
