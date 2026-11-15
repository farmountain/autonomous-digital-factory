# B-EXT-1 — Bootstrap State Readiness (design / precondition specification)

2026-11-15. Purpose: resolve the apply-blocking gap the owner identified —
both Terraform roots currently use default LOCAL state, while the frozen spec
(331f4d6 / b-ext1-terraform-ownership-boundary.md) requires adf-iam-state
(Root A) and adf-tf-state (Root B) as independent remote backends. THIS is a
DESIGN / PRECONDITION document. It does NOT configure the backend, create any
bucket, modify IAM, run apply, or incur spend — those each require their own
authorization.

## 0. Verified current state (read-only, this session)
- NO `backend "..."` block in terraform/iam-bootstrap/*.tf or
  terraform/infrastructure/*.tf  -> both use default local state (terraform.tfstate
  in each root dir).
- No *.tfstate exists under terraform/ (nothing has been applied) -> converting
  to remote backend NOW is CLEAN (no state migration / re-import / recovery
  from legacy local state). This is exactly why the owner flags it as a
  pre-APPLY precondition, not a post-hoc fix.
- Both roots have committed `.terraform.lock.hcl` (provider pins intact).
- Working tree clean.

## 1. Why this is a BLOCKER (not an optimization)
- Applying IAM users/policies/attachments under LOCAL state then adding a
  remote backend later = state migration + resource re-import + recovery risk,
  and the local state (which holds real resource IDs of the three IAM identities)
  would need careful reconciliation. Doing it BEFORE apply keeps provenance
  clean and matches frozen AC-7/AC-8 (independent, versioned, locked,
  mutually-isolated states).

## 2. Required end state (from frozen spec)
| Root | state identity | executor | isolation |
|---|---|---|---|
| terraform/iam-bootstrap/ | adf-iam-state (remote) | adf-bootstrap-admin | op_deploy cannot read; no shared KMS master; recovery via bootstrap owner |
| terraform/infrastructure/ | adf-tf-state (remote) | op_deploy | bootstrap cannot read; no shared KMS master; recovery via op |

AC-7 (confidentiality+recovery isolation), AC-8 (independent execution
authority) both depend on this being a REAL remote state, not two local files.

## 3. Backend mechanism decision (EVIDENCED; resolution belongs to the readiness GO)

BytePlus official docs (docs.byteplus.com/.../tf/Backend + HashiCorp s3 backend):
- BytePlus explicitly supports the Terraform S3 backend against a TOS bucket via
  a CUSTOM ENDPOINT: `https://tos-s3-${region}.bytepluses.com` (e.g.
  `https://tos-s3-ap-southeast-1.bytepluses.com`). TOS exposes AWS-S3-compatible
  object interface. This is the ADVOCATED path; no BytePlus-native backend type
  exists.
- LOCKING: S3 native state locking is `use_lockfile = true` — requires
  Terraform ≥ 1.11. DynamoDB-based locking is DEPRECATED (removal in a future
  minor) and BytePlus has NO DynamoDB service, so DynamoDB locking is OFF the
  table regardless.
- CONCRETE GAP: our required_version is `>= 1.5.0, < 2.0.0` and the local
  toolchain is Terraform 1.9.5. `use_lockfile` (S3-native lock) is NOT available
  below 1.11. => To deliver real locking on adf-iam-state / adf-tf-state, the
  readiness GO must either (a) raise required_version to `>= 1.11, < 2.0.0` and
  use the 1.11+ lockfile path, OR (b) document the residual no-native-lock gap
  as INCONCLUSIVE (explicitly NOT pretending locking exists when it cannot).
  This is a decision for the readiness phase, not assumed here.
- (Also per HashiCorp: S3-compatible backend support is best-effort; endpoint +
  skip-region/credential-validation flags apply.)

This resolves the earlier "OPEN" into a concrete evidenced decision point:
BytePlus S3-compatible backend is viable; the TERRAFORM VERSION for locking is
the open sub-item the readiness GO must settle.

## 4. Readiness work-package scope (items the owner enumerated)
R1. Configure `adf-iam-state` as the independent backend for
    terraform/iam-bootstrap/.
R2. Verify encryption, versioning, locking and access policy of that backend.
R3. Confirm adf-bootstrap-admin CAN use it (read-only probe / init).
R4. Confirm op_deploy has NO access to adf-iam-state (negative probe).
R5. Confirm infrastructure root is on the separate adf-tf-state (not same key).
R6. Run backend init + OFFLINE configuration checks; DO NOT apply.
R7. Document state recovery and abnormal-exit handling (per root, independent).

## 5. Two SEPARATE authorization boundaries (owner's own requirement)
- (a) Creating the adf-iam-state (and adf-tf-state) BUCKETS is a CLOUD resource
  creation that can incur storage/KMS/request cost. It REQUIRES its own
  explicit GO — it must NOT be bundled into Bootstrap Apply, and it must NOT be
  done by this document.
- (b) After the buckets exist, configuring the backend blocks + re-init +
  offline checks + the targeted acceptance = the Bootstrap State Readiness GO.
- Bootstrap APPLY itself remains a further separate GO (post-readiness).

## 6. Acceptance for the readiness phase (proposed; needs owner review + GO)
- AS-1: iam-bootstrap backend == adf-iam-state; infrastructure == adf-tf-state;
  distinct state keys; NO local state remains for either root.
- AS-2: read-only probe shows bootstrap can init the backend; op_deploy cannot
  read adf-iam-state (negative probe fails as expected).
- AS-3: encryption+versioning+locking config evidenced from official docs /
  live inspection, with the exact locking mechanism stated (and any absent
  capability recorded INCONCLUSIVE, per section 3).
- AS-4: recovery + abnormal-exit documented independently per root; no shared
  full-authority identity.
- AS-5: no IAM policy modified; plan still 9 to add under the remote-backed
  config; nothing applied; zero spend.

## 7. Current status
- Backend mechanism decision: OPEN (section 3) — must be resolved during the
  readiness GO.
- adf-iam-state / adf-tf-state buckets: NOT created (needs separate GO).
- Backend config in roots: NOT written (needs readiness GO after buckets).
- Bootstrap Apply / Infrastructure plan+apply: NOT AUTHORIZED.
