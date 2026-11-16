# B-EXT-1 — Execution-strategy pivot (owner): existing identities only, bounded blocker diagnosis

2026-11-16. Owner redirected the program: too much time on ADF-preparation
infrastructure; the objective is implementing ADF, not building process to
prepare for ADF. Security must enable, not become, the project.

Decision: USE EXISTING identities; create NO additional state-backend IAM
identities. Backend state access mapping (both limited to backend ops only):

| Root | execution identity | permitted state |
|---|---|---|
| Root A — iam-bootstrap | adf-bootstrap-admin | adf-iam-state/iam-bootstrap/* only |
| Root B — infrastructure | adf-op-deploy | adf-tf-state/infrastructure/* only |

Scoped to the actual Terraform backend operations only: List objects under the
required state prefix; read/write that state object; create/read/delete the
TF lockfile. NO bucket creation, NO bucket deletion, NO bucket-policy
modification, NO access to the other root's state, NO additional IAM
administration for op-deploy.

Honest caveat (owner-accepted): bootstrap retains IAM-admin authority, so its
access to Root A state is NOT an independent trust domain. Documented, not
glossed over.

Execution rule established: time-boxed blockers. One focused diagnostic
iteration per blocker; if a provider limitation remains, produce a documented
fallback decision, do not loop the same investigation. Do NOT assume adding
IAM permissions fixes a protocol/endpoint incompatibility.

Bounded diagnostic task (this session): the live `403 InvalidPathAccess`
("Forbidden path to access server") Terraform s3-backend init error. Must
distinguish: (1) IAM authorization failure, (2) TOS bucket-policy/prefix
restriction, (3) S3-compatible endpoint/path-style incompatibility, (4)
Terraform backend workspace-discovery (ListObjectsV2 prefix "env:/") being
rejected by TOS.

Hypothesis to test first: `force_path_style=true` forces path-style bucket
requests; TOS returned InvalidPathAccess for a path-style subresource probe
earlier while virtual-host worked. Confirm via a side-by-side direct probe
(path-style vs virtual-host ListObjectsV2, same identity).

Deliverables when the diagnosis completes, for owner approval only (no IAM
execution without a fresh GO): exact policy JSON for each existing identity,
exact resource scopes, expected Terraform backend API operations, one
reproducible positive test + cross-state negative tests, estimated cost/ops
impact (expected zero additional cloud resources).

No new architecture redesign, no identity proliferation, no IAM change without
approval, no Bootstrap Apply / Infrastructure Apply without their respective
GO. After the backend blocker clears, return to the frozen ADF sequence and
resume ADF implementation (external witness/evidence path).
