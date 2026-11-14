# B-EXT-1 — Bootstrap IAM Permission Diagnosis (READ-ONLY)

2026-11-14. GO scope: read-only diagnosis only. No IAM modification, no attach,
no plan re-run, no apply, no provisioning, no spend. Credential values never
printed (all JSON parsed value-safe; only policy-name/type/version/attachment
and Action lists surfaced).

## Identity (GetUser adf-bootstrap-admin) — VERIFIED
- AccountId 3000531536; Trn trn:iam::3000531536:user/adf-bootstrap-admin
- DisplayName "iam_administrator"; Source Platform; Status active
- CreateDate/UpdateDate 20261113T051243Z (matches the rotation window)

## Policy attachments (ListAttachedUserPolicies) — VERIFIED, 3 attached, all System:
| Policy | Category | AccessLevel | PolicyDocument (Action) | covers ecs? |
|---|---|---|---|---|
| IAMFullAccess | iam | ServiceFull | `["iam:*"]` | NO |
| AccessKeySelfManageAccess | iam | ServiceLimited | `["iam:CreateAccessKey","iam:DeleteAccessKey","iam:UpdateAccessKey","iam:ListAccessKeys","iam:ListSecretKeys","iam:GetAccessKeyLastUsed"]` | NO |
| NetworkAdministrator | job_function | (n/a) | `["vpc:*","directconnect:*","cen:*","natgateway:*","clb:*","clblogdelivery:*","vpn:*","alb:*","nat64gateway:*","fasttrack:*","anycasteip:*","privatelink:*","transitrouter:*","crb:*","bis:*","private_zone:*"]` + `["Volc_Observe:*","cloudmonitor:*"]` + `["iam:CreateServiceLinkedRole","iam:ListRoles","iam:GetRole"]` | NO |

GetPolicy (PolicyName + PolicyType System) confirmed each document verbatim.
AttachmentCount: IAMFullAccess=1, AccessKeySelfManageAccess=1, NetworkAdmin=1
(that 1 is the bootstrap user).

## What the attached policies grant — verdict
- IAMFullAccess in BytePlus is **Category=iam, ServiceFull**: Action `iam:*`,
  Resource `*`. It does NOT grant ECS or any non-IAM service.
- Neither of the other two grants ECS.
- => effective authorization of adf-bootstrap-admin does NOT include
  ecs:DescribeImages (nor any ecs:*). This is why the provider's byteplus_images
  data source was denied with AccessDenied during the live plan.

## Relevant system policies NOT attached (from ListPolicies catalog)
- AdministratorAccess: Action ["*"], Resource ["*"], GlobalFull, AttachmentCount 0
  (NOT attached to bootstrap user).
- TOSFullAccess: Action ["tos:*"], AttachmentCount 0 (NOT attached).
- TOSReadOnlyAccess, ReadOnlyAccess exist; neither attached to bootstrap.

## Provider request-side mapping (hypothesis B) — CONFIRMED (client side)
- provider 0.0.25 binary contains:
  byteplus/ecs/image.(*ByteplusImageService).DatasourceResources and
  dataSourceByteplusImagesRead, plus the ECS `DescribeImages` API op string.
- So terraform's byteplus_images data source does invoke DescribeImages.
  This is CLIENT-side evidence only; the IAM Action naming ("ecs:DescribeImages")
  is the provider/serving mapping and is still subject to server-side IAM
  semantics (see findings).

## Root-cause classification
| hypothesis | result |
|---|---|
| A. IAMFullAccess == ECS full-service | REFUTED — IAMFullAccess is iam:* only (Category=iam) |
| B. Provider requests wrong Action/API | NOT SUPPORTED by evidence; provider references DescribeImages; no Deny/condition involved |
| C. Attached policy differs from expectation | CONFIRMED root cause — bootstrap has 3 policies, NONE grant ecs; AdministratorAccess (all-service) exists but is not attached |
| Explicit Deny / condition / resource-scope | NONE present in the 3 attached policy documents |

ROOT CAUSE: adf-bootstrap-admin lacks ANY ECS permission. It has IAM-manage
(IAMFullAccess=iam:*, plus self-access-key) and network/cloudmonitor, but no
ecs:DescribeImages => byteplus_images data source is denied. This is a POLICY
MISSING (permission-scope) cause, not a provider/API mapping bug and not an
explicit deny.

## Evidence state per item
- Provider request-side mapping .... PARTIAL-ENOUGH (binary op present; server IAM
  Action grammar still provider/serving-defined, not independently re-derivable
  from CLI)
- Actual policy attachments ......... VERIFIED (3, System, documents read)
- Effective permission .............. DERIVED from attached docs (no ecs). A live
  "effective permissions" viewer is NOT exposed by this CLI — recorded as a
  bounded gap; the derived conclusion is supported by the 3 verbatim documents.
- Explicit Deny / conditions ......... NONE in attached docs (VERIFIED absent)
- Root cause ......................... policy missing for ecs (CONFIRMED)

## Minimum corrective action (NOT executed; separate authorization required)
To unblock the plan, adf-bootstrap-admin needs ECS read (minimally ecs:DescribeImages;
for a full plan/apply it needs the ECS instance-create/start/stop rights the
profile declares). Two candidate shapes, each REQUIRES an explicit IAM-modification
GO and is treated as a trust decision (do not auto-attach):
  1) Attach ECS-scoped policy (least privilege; e.g. ecs:DescribeImages +
     ecs:* used by byteplus_ecs_instance) to the bootstrap executor, OR
  2) Attach the System AdministratorAccess (Action ["*"]) — BROADER than the
     design's bootstrap-only intent; NOT recommended without confirming the
     bootstrap IAMFullAccess-scope decision first.
Neither was performed. No IAM/plan/apply/spend occurred under this GO.
