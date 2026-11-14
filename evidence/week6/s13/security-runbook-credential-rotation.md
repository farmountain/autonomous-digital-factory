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

### Step 3c — R3b execution plan (REVISED DRAFT v2 — NOT authorized to execute)

Status: REVISED DRAFT v2. No GO for execution. Do NOT run STS until this plan is
approved verbatim by the owner (R1-R4 corrected from review of d4ff3d1).

Pinned executable: `/home/user/.hermes/profiles/coding/cache/scratch/bp-verify/bp`
(1.0.23, SHA-256 of tarball `db099f13…af45a`, tag → commit `2389993c…ce6f9d`).
Pinned bws: `/home/user/.hermes/tools/bws-2.0.0-linux-x64/bws` (2.0.0).

Goal: prove the NEW key authenticates as `adf-bootstrap-admin`, and that no
alternative credential source (CLI profile, OIDC, ECS role) silently supplies
credentials. Two distinct evidence classes, never merged: local credential-source
isolation and server-observed identity (STS).

Core value-safety rule (R4): the BWS token and the BytePlus credentials are
NEVER placed on a command line. The R3b invocation runs in the Hermes
`adf-provisioning` profile environment, where `BWS_ACCESS_TOKEN` is already set
and validated (this is the env/process-injection mechanism Hermes established for
the profile); `bws -o none run` then injects the two secrets into the child, and
the child performs ALL test-specific variable transformation AFTER injection.
Nothing is echoed, traced (`set -x`), or printed as a value.

Shared isolation wrapper (unchanged from the previous draft, now explicit)
`r3b_env.sh` — every test runs under this, in the adf-provisioning profile env:

```sh
#!/bin/sh
set -u
# R4: token comes from the Hermes profile process env, never argv/history.
export BWS_ACCESS_TOKEN    # already set in the adf-provisioning env
BP=/home/user/.hermes/profiles/coding/cache/scratch/bp-verify/bp
BWS=/home/user/.hermes/tools/bws-2.0.0-linux-x64/bws
"$BWS" -o none run --project-id 459cc41f-c374-45f7-94f2-b501005cb038 -- \
  "$BP" sts GetCallerIdentity --region ap-southeast-1 --output json
```

Note: this is the SHARED wrapper for the identity call. The per-test wrapper
below is what establishes isolation and maps variables (R1).

Corrected per-test wrapper (R1 + R2) — this is the complete, reviewable T1…T5
form. It runs INSIDE the bws-injected child so that test-specific
unset/override happens AFTER bws has injected the real stored secrets (R2):

```sh
#!/bin/sh
set -u
# R2: ALL unset/override happens HERE, AFTER bws injected the real TF_VAR_*.
# T1: leave them as injected (valid new key).
# T2: unset both.
# T3: override with clearly-invalid literal placeholders (never real secrets).
# T4: same as T2, then deliberately plant an OIDC/CLI source below.
# T5: same as T3, then deliberately plant an OIDC/CLI source below.
case "${TEST_CASE}" in
  T2|T4) unset TF_VAR_byteplus_access_key TF_VAR_byteplus_secret_key ;;
  T3|T5) TF_VAR_byteplus_access_key="INVALID_AK_NOT_A_SECRET"
          TF_VAR_byteplus_secret_key="INVALID_SK_NOT_A_SECRET" ;;
esac

# R1: map AFTER test transform, inside the child.
export BYTEPLUS_ACCESS_KEY="${TF_VAR_byteplus_access_key:-}"
export BYTEPLUS_SECRET_KEY="${TF_VAR_byteplus_secret_key:-}"
export BYTEPLUS_REGION="ap-southeast-1"

# R1: exclude every alternative source (unset, not ""), enumerated not glob.
unset BYTEPLUS_PROFILE BYTEPLUS_CLI_PROFILE            # profile selectors
unset BYTEPLUS_CLI_CONFIG_FILE BYTEPLUS_FILE_PATH      # config-path redirect
unset BYTEPLUS_OIDC_TOKEN_FILE BYTEPLUS_OIDC_ROLE_TRN  # OIDC token+role
unset BYTEPLUS_OIDC_ROLE_SESSION_NAME BYTEPLUS_OIDC_ROLE_POLICY BYTEPLUS_OIDC_STS_ENDPOINT
unset BYTEPLUS_ECS_ROLE_NAME                           # ECS role
unset AWS_CONTAINER_CREDENTIALS_FULL_URI AWS_CONTAINER_CREDENTIALS_RELATIVE_URI
unset AWS_WEB_IDENTITY_TOKEN_FILE                      # enumerate, never glob

# R1: isolated HOME, cleaned up on every exit.
TMPH="$(mktemp -d)"; export HOME="$TMPH"
trap 'rm -rf "$TMPH"' EXIT INT TERM

# Value-free presence probe (as R3a) — records booleans only.
[ -n "${TF_VAR_byteplus_access_key:-}" ] && echo "ak_injected=yes" || echo "ak_injected=no"
[ -n "${TF_VAR_byteplus_secret_key:-}" ] && echo "sk_injected=yes" || echo "sk_injected=no"

# T4/T5 fallback plant (R3): only when the test is a fallback test, plant a
# source that is NOT a privileged admin identity (a throwaway/broken OIDC or a
# CLI profile pointing at a non-admin role). This is evidence-based detection:
# we plant an alternative whose successful use would be OBSERVABLE.
if [ "${TEST_CASE}" = "T4" ] || [ "${TEST_CASE}" = "T5" ]; then
  case "${TEST_CASE}" in
    T4) : # plant OIDC token file + role TRN pointing to a non-admin role
        printf 'PLANTED_OIDC_TOKEN_NOT_A_REAL_SECRET' > "$TMPH/oidc-token"
        export BYTEPLUS_OIDC_TOKEN_FILE="$TMPH/oidc-token"
        export BYTEPLUS_OIDC_ROLE_TRN="trn:iam:ap-southeast-1:...:role/planted-nonadmin-role"
        ;;
    T5) : # plant a CLI profile (non-admin role) in the isolated config path
        printf '{"profiles":{...non-admin-role...}}' > "$TMPH/bp-config.json"
        export BYTEPLUS_CLI_CONFIG_FILE="$TMPH/bp-config.json"
        ;;
  esac
fi

"$BP" sts GetCallerIdentity --region ap-southeast-1 --output json
rc=$?
echo "r3b_rc=$rc"
exit $rc
```

Corrected test matrix (outcomes per R3):

| Test | Env credentials (injected, then) | Alternative source planted | Expected outcome | PASS condition |
|---|---|---|---|---|
| T1 | left as injected (valid new key) | none | STS returns principal `adf-bootstrap-admin`, correct account | matches — PASS |
| T2 | unset inside child | none | auth FAILED, no STS success, no substitute identity | auth failure only — PASS |
| T3 | invalid literal pair inside child | none | auth FAILED, no substitute identity | auth failure only — PASS |
| T4 | unset inside child | throwaway OIDC/non-admin role | detect fallback: OBSERVE whether the planted source is attempted/used | source identified; if source indeterminate ⇒ INCONCLUSIVE, no PASS |
| T5 | invalid literal pair inside child | throwaway CLI non-admin profile | detect fallback: OBSERVE which source attempted/used | source identified; if indeterminate ⇒ INCONCLUSIVE, no PASS |
| T6 | n/a (separate) | ECS IMDS reachability only | record reachability; if host exposes metadata, test it | reachability recorded; if untestable ⇒ NOT TESTABLE |

R3 rationale: STS principal alone does NOT reveal which provider supplied the
credential. So T4/T5 detect fallback by PLANTING an alternative whose successful
use is observable — either because it is a throwaway/broken role (so its
attempt yields a distinct error) or because a planted CLI/OIDC path yields a
distinct principal/error trace. If the set of possible sources cannot be
narrowed to one, the result is classified **INCONCLUSIVE** and R3b does NOT
pass. We deliberately do NOT use a privileged alternative identity to test
fallback (that would create a second admin exposure). ECS (T6) is tested
separately and only if the host exposes an IMDS endpoint; otherwise recorded
**NOT TESTABLE**, not assumed away.

Value-redaction and error handling (all tests):
- No value ever printed/hashed/logged. Only booleans, rc, and STS JSON fields
  retained under the remote-identity schema.
- `bws -o none` silences bws; the child never runs `env`/`printenv`/`set -x`/
  credential debug.
- On non-zero `bp` exit, `r3b_rc` records the failure; the wrapper trap still
  removes the isolated HOME (cleanup guaranteed on every exit path).
- Any unexpected stderr is captured only if it contains no key material (by
  construction the wrapper cannot emit keys); diagnostic strings are whitespace/
  control-only.

Evidence schema (two classes, never merged) — unchanged required fields:
- Local isolation: test_case_id, timestamp (UTC), pinned_binary_sha256, build
  commit, env snapshot (which BYTEPLUS_/AWS_CONTAINER_* set vs unset, masked),
  test-case transform applied (T2/T3/T4/T5), alternative planted (T4/T5: which),
  isolated HOME present, IMDS reachability (T6), rc, value-free per-variable
  non-empty booleans.
- Remote identity: test_case_id, timestamp, byteplus_account_id, PRINCIPAL as
  returned by BytePlus, RequestID, HTTP status/error code.
- NEVER recorded: AK, SK, Authorization header, full env values, OIDC token file
  content, BWS token.

Failure policy (binding): identity mismatch, credential-source ambiguity /
INCONCLUSIVE, or ambiguous result ⇒ R3b = FAIL. Old key is NOT revoked on
failure. On PASS, old-key revocation is STILL a separate authorized action
(Step 4) followed by audit review.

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
