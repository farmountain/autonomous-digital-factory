# Credential Rotation Runbook — adf-bootstrap-admin (BytePlus) — PREPARATION ONLY

Tasked by owner. This document is the *preparation* for rotation; the actual
rotation steps (BytePlus console + Bitwarden web) are performed by the account
OWNER, never by an agent, and the secret VALUES never enter the conversation,
any file, or the evidence trail. Owner-executed only.

## Policy

- Exposed credentials are treated as compromised (see ADF-SEC-2026-0001).
- `adf-bootstrap-admin` carries IAMFullAccess: rotation is REQUIRED before any
  further Terraform plan/apply or cloud operation.
- New values are entered ONLY at the Bitwarden web interface (or a machine-bound
  loader), never pasted to chat, never written to a file, never echoed.

## Owner execution steps

### Step 1 — Create a new credential pair for adf-bootstrap-admin (BytePlus IAM)

1. Sign in to BytePlus Console as the account root (not adf-bootstrap-admin).
2. IAM > Users > `adf-bootstrap-admin` > Credentials / Access Keys.
3. Create a NEW access/secret key pair. Download/guard it locally (owner's secure
   storage). Do NOT keep it in the repo or email it.

### Step 2 — Update Bitwarden Secrets Manager project ADF-BEXT1-bootstrap

In the Bitwarden web app, project `ADF-BEXT1-bootstrap`, update exactly two secrets:

| Secret key | New value |
|-----------|-----------|
| TF_VAR_byteplus_access_key | new access key (owner-inputed) |
| TF_VAR_byteplus_secret_key | new secret key (owner-inputed) |

No other secret in the project is affected. Keep this project scoped to the two
BytePlus-bootstrap secrets only (never mix AI keys / personal passwords).

### Step 3 — Verify (two SEPARATE checks; R3a and R3b are distinct, never conflated)

**R3a — Safe presence check (no value output).**
Confirm the two credential variables are injected WITHOUT printing their values.
The `env` form is FORBIDDEN here (it prints the injected TF_VAR_* values back to
the line, re-exposing the credentials — the same leak as the incident). Use a
presence check that emits nothing but a confirmation line:

  bws -o none run --project-id 459cc41f-c374-45f7-94f2-b501005cb038 -- \
    sh -c '
      test -n "$TF_VAR_byteplus_access_key" &&
      test -n "$TF_VAR_byteplus_secret_key" &&
      printf "Both credential variables are present.\n"
    '

Expected output: exactly `Both credential variables are present.` — nothing more.

R3a EXECUTED 2026-11-13/14 under R3a-only GO: both variables present & non-empty,
exit 0 (value-free diagnostics corroborated). Note: the inline `sh -c` form can
mangle under nested quoting; a file-based check (`r3a_check.sh`) is the
reproducible form. Presence only — R3b is required for identity/key validity.

**R3b — Caller-identity check (separate check; use BytePlus STS GetCallerIdentity).**
The presence check proves only that variables were injected; it does NOT prove
the new key authenticates as `adf-bootstrap-admin`. Use the BytePlus dedicated
caller-identity API — STS `GetCallerIdentity` (BytePlus STS action
`GetCallerIdentity`; official CLI form `bp sts GetCallerIdentity`, endpoint
`sts.byteplusapi.com`, region `ap-southeast-1`) — signed with the NEW key. It
returns the identity whose credentials actually authorized the request.

Acceptance for R3b:
1. Make a signed `GetCallerIdentity` request using the NEW key (via the
   value-safe injection: `bws -o none run --project-id <id> -- bp sts
   GetCallerIdentity --region ap-southeast-1`). Do NOT use `GetUser` on a named
   target — that returns a *specified user's* profile and does not prove the
   current signer's identity. Unambiguous caller identity comes from STS
   `GetCallerIdentity`, not from querying another user.
2. The returned principal / canonical identity must correspond to
   `adf-bootstrap-admin`. Record ONLY the principal identity name, the account,
   the request status/result and the RequestID — NEVER the AK/SK or the
   Authorization header.
3. If the identity does not match `adf-bootstrap-admin`, or cannot be confirmed,
   R3b = FAIL. In that case DO NOT proceed to revoke the old key; stop and
   investigate.
   Note: the presence check (R3a) and the identity check (R3b) are two separate
   checks and must not be conflated — presence ≠ authentication identity.

### Step 3b — Pinned and verified BytePlus CLI (supply-chain pin)

Stage-1 authorisation (2026-11-13) covered CLI pin/verify only. Result (verified,
recorded 2026-11-14):

- Release: `byteplus-cli v1.0.23`, GitHub `byteplus-sdk/byteplus-cli`, published
  2026-11-05T09:04:26Z, not draft/prerelease.
- Checksum manifest: `byteplus-cli_1.0.23_SHA256SUMS`, re-fetched over TLS from
  the release and byte-identical to the download. `sha256sum -c` on the
  linux_amd64 tarball → **OK**.
- linux_amd64 tarball SHA-256: `db099f13c6a8f175a54464e8e75fe469a0fc88934d6dca63f0372425d97af45a`
  (matches the official manifest exactly).
- Provenance (lightweight tag): `v1.0.23` → commit
  `2389993cbc145944e5e5de541995f674bbce6f9d`, dated 2026-11-05T08:58:31Z, author
  李书翔, message "Merge 'release/v1.0.23' into 'master'", parents
  `d5f681c982` + `ca20c88a16`.
  The release tag resolves to the pinned source commit. The downloaded release
  artifact's integrity is verified against the publisher's checksum. A
  cryptographically verifiable binding between this artifact and a build from
  that source commit has NOT been established.
- Extracted `bp` from the verified tarball: reports `1.0.23`, ELF64 x86-64,
  11,509,760 bytes.

Execution READS this pinned binary. Do NOT install an arbitrary `latest`.

### Step 3c — R3b execution plan (REVIEW DRAFT — NOT authorized to execute)

Status: REVIEW DRAFT. No GO for execution. Do NOT run STS until this plan is
approved verbatim by the owner.

Pinned executable: `/home/user/.hermes/profiles/coding/cache/scratch/bp-verify/bp`
(1.0.23, SHA-256 of tarball `db099f13…af45a`, tag → commit `2389993c…ce6f9d`).

Goal: prove the NEW key authenticates as `adf-bootstrap-admin`, and that no
alternative credential source (CLI profile, OIDC, ECS role) can supply the
credentials. Two distinct evidence classes must both be collected and kept
separate: credential-source isolation (local) and server-observed identity (STS).

Isolation harness — every test runs under this env (value-safe):
- `bws -o none run --project-id 459cc41f-c374-45f7-94f2-b501005cb038 -- <script>`
- map `TF_VAR_byteplus_access_key`→`BYTEPLUS_ACCESS_KEY`,
  `TF_VAR_byteplus_secret_key`→`BYTEPLUS_SECRET_KEY`, set `BYTEPLUS_REGION=ap-southeast-1`
- `unset` (not `=""`): BYTEPLUS_PROFILE, BYTEPLUS_CLI_PROFILE,
  BYTEPLUS_CLI_CONFIG_FILE, BYTEPLUS_FILE_PATH, BYTEPLUS_OIDC_TOKEN_FILE,
  BYTEPLUS_OIDC_ROLE_TRN, BYTEPLUS_OIDC_ROLE_SESSION_NAME, BYTEPLUS_OIDC_ROLE_POLICY,
  BYTEPLUS_OIDC_STS_ENDPOINT, BYTEPLUS_ECS_ROLE_NAME, and each known
  AWS_CONTAINER_CREDENTIALS_*/web-identity token var (enumerated individually,
  not via glob)
- isolate `HOME="$(mktemp -d)"`; cleanup trap removes it on every exit path
- registry: NO `env`, `printenv`, `set -x`, credential debug; ERROR_OUT=none
  from bws; values never printed/hashed/logged

Test matrix:

| Test | Env credentials | Alternative source | Expected outcome | Evidence captured |
|---|---|---|---|---|
| T1 | valid new key | absent (isolated HOME) | STS returns principal `adf-bootstrap-admin`, correct account | principal, account, RequestID, rc |
| T2 | missing (unset) | absent | auth FAILED (no STS success) | rc, error code |
| T3 | invalid complete pair | absent | auth FAILED; no alternate identity | rc, error code |
| T4 | missing | deliberately available OIDC or CLI profile (planted in isolated HOME) | OBSERVE: does fallback occur? record, do not assert | source observed, rc |
| T5 | invalid pair | deliberately available OIDC/CLI profile | OBSERVE: does fallback occur? record, do not assert | source observed, rc |
| T6 | (separate) | ECS IMDS metadata endpoint | only if host exposes an IMDS endpoint; record reachability, or record ECS-not-testable | reachability, rc |

T4/T5 are detect-only. If they reveal fallback to an alternative source, that is a
FINDING that blocks R3b PASS until resolved; it does not get forced green.

Command template (T1, value-safe):
```
env BWS_ACCESS_TOKEN=<from adf-provisioning .env> \
  /home/user/.hermes/tools/bws-2.0.0-linux-x64/bws -o none run \
    --project-id 459cc41f-c374-45f7-94f2-b501005cb038 -- \
  /home/user/.hermes/profiles/coding/cache/scratch/bp-verify/bp \
    sts GetCallerIdentity --region ap-southeast-1 --output json
```
(For T2/T3 the TF_VAR_* are unset/overridden with invalid values before bws run;
for T4/T5 an OIDC token file + role TRN or a CLI profile are planted inside the
isolated HOME.)

Evidence schema (two classes, never merged):
- Local isolation: test_case_id, timestamp (UTC), pinned_binary_sha256,
  build_commit, env snapshot (masked: which BYTEPLUS_*/AWS_CONTAINER_* set vs
  unset), isolated HOME present, alternative planted (which), IMDS reachability,
  rc, and a value-free per-variable non-empty boolean (as in R3a).
- Remote identity: test_case_id, timestamp, byteplus_account_id,
  PRINCIPAL as returned by BytePlus, RequestID, HTTP status/error code.
- NEVER recorded: AK, SK, Authorization header, full env values, OIDC token file
  content.

Failure policy (binding): identity mismatch, credential-source ambiguity, or
ambiguous result ⇒ R3b = FAIL. Old key is NOT revoked on failure. On PASS, old-key
revocation is STILL a separate authorized action (Step 4) followed by audit review.

### Step 4 — Revoke the OLD (exposed) access key

Back in BytePlus IAM, mark the previous access key as inactive/delete it. The old
key must not be able to authenticate after this step.

### Step 5 — Audit-log check

In BytePlus, review the audit / access-log of actions performed by the
compromised key during the exposure window (2026-11-13 ~13:00Z onward, plus before
if discoverable). Confirm NO unexpected API call created/modified/deleted resources
or touched evidence. Record findings back into ADF-SEC-2026-0001 (section 6, R5/R6).

## After rotation completes (owner confirms)

- Return here is gated: read-only Terraform plan may then be re-authorized.
- Re-run the incident record's remediation checklist to completion.
- Only then discuss supplying real Machine A/B CIDRs for the plan.

## Agent guardrails (binding)

- Agent will not run any further `terraform` command, `refresh`, `apply`, or
  BytePlus API call until the owner explicitly re-authorizes after rotation.
- Agent will not print, store, or accept secret values in any form.
- Agent will not widen the existing B-EXT-1 authorization.
