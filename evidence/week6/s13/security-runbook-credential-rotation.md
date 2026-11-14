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

### Step 3c — R3b execution plan (REVISED DRAFT v3 — NOT authorized to execute)

Status: REVISED DRAFT v3. No GO for execution. Do NOT run STS until this plan is
approved verbatim by the owner (v3 corrects R1-R4 from review of v2/85fcd0c).

Pinned executable: `/home/user/.hermes/profiles/coding/cache/scratch/bp-verify/bp`
(1.0.23, SHA-256 of tarball `db099f13…af45a`, tag → commit `2389993c…ce6f9d`).
Pinned bws: `/home/user/.hermes/tools/bws-2.0.0-linux-x64/bws` (2.0.0).

Goal: prove the NEW key authenticates as `adf-bootstrap-admin`, and that no
alternative credential source (CLI profile, OIDC, ECS role) silently supplies
credentials. Two distinct evidence classes, never merged: local credential-source
isolation and server-observed identity (STS).

R4 core rule (unchanged): the BWS token and the BytePlus credentials are NEVER on
a command line. R3b runs in the Hermes `adf-provisioning` profile env (BWS token
already set/validated there); `bws -o none run` injects the two secrets into its
child; all test-specific transformation happens in that child; nothing is echoed,
traced (`set -x`), or printed as a value.

=======================================================================
R1 FIX — closed, connected execution chain (one path, TEST_CASE as argv)
=======================================================================
There are exactly TWO scripts, chained so every test flows through the SAME
connected path:
  r3b_outer.sh  -> (bws -o none run, injects TF_VAR_*) ->  r3b_test.sh "$TEST_CASE"
`r3b_test.sh` is the DIRECT child of `bws run`, so it receives the injected
variables; it performs the test transform, source isolation, mapping, and STS
call. TEST_CASE is passed as a positional argument (argv), NOT via env — this is
safe (it is not a secret) and cannot collide with the unset that `set -u` guards
against.

r3b_outer.sh (ALL tests start here; value-safe):
```sh
#!/bin/sh
set -u
# R4: BWS token is already in the adf-provisioning process env. Never argv.
# Usage: r3b_outer.sh <T1|T2|T3|T4|T5|T6>
TEST_CASE="${1:?usage: r3b_outer.sh <T1..T6>}"
case "$TEST_CASE" in T1|T2|T3|T4|T5|T6) : ;; *) echo "bad TEST_CASE"; exit 2 ;; esac
BWS=/home/user/.hermes/tools/bws-2.0.0-linux-x64/bws
R3B_TEST=/home/user/.hermes/profiles/coding/cache/scratch/r3b_test.sh
# Inject TF_VAR_* into r3b_test.sh; TEST_CASE travels as argv (not env).
"$BWS" -o none run --project-id 459cc41f-c374-45f7-94f2-b501005cb038 -- \
  "$R3B_TEST" "$TEST_CASE"
exit $?
```

r3b_test.sh "$TEST_CASE" (direct child of bws; the ONLY place TF_VAR_* are read):
```sh
#!/bin/sh
set -u
TEST_CASE="${1:?usage: r3b_test.sh <T1..T6>}"
case "$TEST_CASE" in T1|T2|T3|T4|T5|T6) : ;; *) exit 2 ;; esac
BP=/home/user/.hermes/profiles/coding/cache/scratch/bp-verify/bp
echo "test_case=$TEST_CASE"

# --- T1: use injected (valid new key).
# --- T2/T4: unset both AFTER bws injected them. T3/T5: override with non-secret invalids.
case "$TEST_CASE" in
  T2|T4) unset TF_VAR_byteplus_access_key TF_VAR_byteplus_secret_key ;;
  T3|T5) TF_VAR_byteplus_access_key="INVALID_AK_NOT_A_SECRET"
          TF_VAR_byteplus_secret_key="INVALID_SK_NOT_A_SECRET" ;;
esac

# --- R1 map, AFTER the test transform.
export BYTEPLUS_ACCESS_KEY="${TF_VAR_byteplus_access_key:-}"
export BYTEPLUS_SECRET_KEY="${TF_VAR_byteplus_secret_key:-}"
export BYTEPLUS_REGION="ap-southeast-1"

# --- R4: permanently clear every alternative provider signal (unset, not "").
unset BYTEPLUS_PROFILE BYTEPLUS_CLI_PROFILE
unset BYTEPLUS_CLI_CONFIG_FILE BYTEPLUS_FILE_PATH
unset BYTEPLUS_SESSION_TOKEN
unset BYTEPLUS_OIDC_TOKEN_FILE BYTEPLUS_OIDC_ROLE_TRN BYTEPLUS_OIDC_ROLE_SESSION_NAME
unset BYTEPLUS_OIDC_ROLE_POLICY BYTEPLUS_OIDC_STS_ENDPOINT
unset BYTEPLUS_ECS_ROLE_NAME
unset AWS_CONTAINER_CREDENTIALS_FULL_URI AWS_CONTAINER_CREDENTIALS_RELATIVE_URI
unset AWS_WEB_IDENTITY_TOKEN_FILE

# --- T6: ECS exclusion is PROVEN, not assumed (R4 fix): probe the metadata
#     endpoint reachability. Unset var does NOT disable ECS IMDS, so record it.
if curl -sS --max-time 2 -o /dev/null http://169.254.169.254/latest/meta-data/; then
  echo "ecs_imds=REACHABLE"
else
  echo "ecs_imds=UNREACHABLE"
fi

# --- isolated HOME, cleaned on every exit (including bp failure).
TMPH="$(mktemp -d)"; export HOME="$TMPH"
trap 'rm -rf "$TMPH"' EXIT INT TERM

# --- value-free presence booleans (as R3a).
[ -n "${TF_VAR_byteplus_access_key:-}" ] && echo "ak_injected=yes" || echo "ak_injected=no"
[ -n "${TF_VAR_byteplus_secret_key:-}" ] && echo "sk_injected=yes" || echo "sk_injected=no"

# --- T4/T5: R3 fix — NO fake/placeholder alternative sources. They may only run
#     when a REAL, NON-ADMIN OIDC/CLI test identity has been provisioned under a
#     separate authorization; otherwise they are NOT TESTABLE and are skipped.
case "$TEST_CASE" in
  T4|T5)
    if [ "${R3B_ALT_TESTABLE:-no}" = "yes" ]; then
      echo "fallback_test=ARMED"   # real non-admin alt identity is provisioned
    else
      echo "fallback_test=NOT_TESTABLE_ALT_IDENTITY_NOT_PROVISIONED"
      exit 3
    fi ;;
esac

# --- STS identity call.
"$BP" sts GetCallerIdentity --region ap-southeast-1 --output json >/tmp/r3b.out 2>/tmp/r3b.err
RCF=$?
echo "r3b_rc=$RCF"
# cat the response ONLY if it contains no key material; classify below.
exit 0
```

R2/T2-T3 FIX — attribution, not any-nonzero-exit:
A non-zero exit is NOT evidence of "auth fail-closed". T2/T3 PASS only when the
response is an ATTRIBUTABLE BytePlus authentication rejection (an IAM authentication
error such as SignatureDoesNotMatch / InvalidAccessKey / AccessDenied returned by
BytePlus STS with a specific error code). Local config/network/DNS/TLS/CLI errors
are classified INCONCLUSIVE (R2 fix). Classification table below.

R3 FIX — fallback detection is evidence-based, not assumed:
STS principal alone does NOT prove the provider. Fake OIDC strings / dotted TRNs /
invalid JSON profiles are removed; they cannot demonstrate that the SDK attempted
a provider. T4/T5 MAY only run when a real non-admin OIDC or CLI test identity has
been provisioned (separate authorization) so that fallback yields an attributable
principal/error. Until then T4/T5 = NOT TESTABLE (skipped, exit 3). ECS tested only
via the reachability probe (T6); an UNREACHABLE result + the isolated env is the
evidence that ECS cannot supply the credential; if REACHABLE, it is tested
separately, never assumed away.

Decision table (PASS / FAIL / INCONCLUSIVE / NOT TESTABLE):

| Test | Env creds after inject | Alternative | Decision rule |
|---|---|---|---|
| T1 | valid (unchanged) | none | STS principal == adf-bootstrap-admin + correct account => PASS; else FAIL |
| T2 | unset in child | none | BytePlus-returned auth-rejection code => PASS (fail-closed). Non-zero exit from CONFIG/NET/TLS/CLI => INCONCLUSIVE. STS success => FAIL. |
| T3 | invalid literal pair | none | BytePlus-returned auth-rejection code => PASS. CONFIG/NET/TLS/CLI error => INCONCLUSIVE. STS success => FAIL. |
| T4 | unset in child | real non-admin alt identity | attributable fallback observed => record; if source unidentifiable => INCONCLUSIVE; no alt identity provisioned => NOT TESTABLE |
| T5 | invalid literal pair | real non-admin alt identity | same as T4 |
| T6 | n/a | ECS IMDS reachability | IMDS UNREACHABLE + isolated env => evidence ECS excluded (PASS for exclusion); IMDS REACHABLE => separate ECS test required; else NOT TESTABLE |

Value-redaction and error handling (all tests):
- No value ever printed/hashed/logged. Only booleans, rc, STS JSON fields under the
  remote-identity schema, and attributed error codes.
- `bws -o none` silences bws; child never runs `env`/`printenv`/`set -x`/credential
  debug.
- On `bp` non-zero exit, `r3b_rc` records it AND the classification reason (auth
  rejection vs config/network); the trap still removes the isolated HOME.
- Diagnostics carry no key material by construction.

Evidence schema (two classes, never merged) — unchanged required fields:
- Local isolation: test_case_id, timestamp (UTC), pinned_binary_sha256, build
  commit, env snapshot (which BYTEPLUS_/AWS_CONTAINER_* were set vs unset, masked),
  test-case transform applied (T2/T3/T4/T5), alternative provisioned (T4/T5),
  isolated HOME present, IMDS probe result (ecs_imds=REACHABLE/UNREACHABLE) (T6),
  rc, value-free per-variable non-empty booleans.
- Remote identity: test_case_id, timestamp, byteplus_account_id, PRINCIPAL as
  returned by BytePlus, RequestID, HTTP status/error code.
- NEVER recorded: AK, SK, Authorization header, full env values, OIDC token file
  content, BWS token, cli profile secrets.

Failure policy (binding): identity mismatch, credential-source ambiguity /
INCONCLUSIVE, ambiguous result, or any NOT TESTABLE dependency that the test
intends to exercise ⇒ R3b = FAIL. Old key is NOT revoked on failure. On PASS,
old-key revocation is STILL a separate authorized action (Step 4) followed by
audit review.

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
