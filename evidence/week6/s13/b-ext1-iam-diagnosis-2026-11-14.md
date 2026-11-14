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

## Root-cause classification (REVISED 2026-11-14 — corrected after design re-read)
| hypothesis | result |
|---|---|
| A. IAMFullAccess == ECS full-service | REFUTED — IAMFullAccess is `iam:*` only (Category=iam). This is BY DESIGN: adf-bootstrap-admin is the IAM-bootstrap-only executor. |
| B. Provider requests wrong Action/API | NOT SUPPORTED; provider references DescribeImages; no Deny/condition involved |
| C. Attached policy differs from expectation | The 3 attachments are COHERENT with bootstrap's IAM role (iam:* + self-key + network-admin). No missing attach. |
| CORRECT ROOT CAUSE (corrected) | The failure is a CONFIGURATION/ORCHESTRATION LAYERING error, NOT a bootstrap permission gap. The single monolithic terraform config (IAM phase + ECS/infra phase) was run WHOLLY under adf-bootstrap-admin. Bootstrap's IAMFullAccess correctly excludes ecs:DescribeImages, so the ECS/image portion of that one-run failed. The plan should have been scoped/run as TWO phases by execution identity: (1) adf-bootstrap-admin creates the 3 IAM accounts/policies/attachments (its designed job — this ACTUALLY WORKED in the instrumented plan: the 9 iam_* resources were "will be created"), then (2) switch to op_deploy (created in phase 1) to plan/apply the infra (VPC/subnet/SG/buckets/ECS). See identities.tf header + phase-b-ext-bext1-auth-package.md line 101 ("terraform plan reviewed, applied under the op identity"). |

The earlier "minimum corrective action = attach ECS/AdministratorAccess to
bootstrap" (below) is WITHDRAWN as wrong: it would leak bootstrap-only into
infra execution and contradict the design's identity separation.

## Correct mitigating action (NOT executed; requires explicit GO)
No IAM change. Realign the RUN LAYERING, not the permissions:
1. IAM-bootstrap phase: run terraform (scoped, e.g. -target to the iam_*
   resources, or a split config) under adf-bootstrap-admin to create
   op_deploy / witness_service / verifier + policies + attachments. Bootstrap
   already has the iam:* it needs; this is the phase the plan's 9 iam_* "will
   be created" resources already proved.
2. op phase: switch execution identity to op_deploy (now exists) for
   VPC/subnet/SG/buckets/ECS. Confirm op_deploy's op-deploy policy includes the
   READ actions the infra data sources need — e.g. ecs:DescribeImages for the
   byteplus_images data source, and the equivalent vpc/tos reads — since the
   current op_deploy policy lists creates/starts/stops but may lack the
   Describe/read actions a plan performs. That is an op_deploy-policy check
   (scope the op identity), NOT a bootstrap grant.

SECOND FINDING (config-level, verified from terraform/identities.tf):
the op_deploy policy currently grants ONLY create/start/stop actions
(`vpc:CreateVpc/CreateSubnet/CreateSecurityGroup`, `ecs:CreateInstance/
StartInstance/StopInstance`, `tos:CreateBucket/CreateBucketEncryption`).
It has NO read/Describe actions. A terraform PLAN under op_deploy performs
read data-source lookups (byteplus_images => ecs:DescribeImages, plus
vpc/tos reads), so the op phase would hit the SAME class of AccessDenied
its current policy does not cover reads. This is an op_deploy-policy scope
gap to close in the same realignment (add the read/Describe actions the
plan performs), still at config-doc level — no IAM change and no edit was
made to identities.tf under this diagnostic GO.
Either needs a fresh explicit GO before any run. None was executed.
