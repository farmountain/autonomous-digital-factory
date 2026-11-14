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

Acceptance for R3b (full execution plan and classifier in Step 3c):
1. Make a signed `GetCallerIdentity` request using the NEW key.
2. CLASSIFY the structured response (Step 3c): the T1 positive control must
   return principal `adf-bootstrap-admin` + correct account; T2/T3 must show an
   ATTRIBUTABLE BytePlus authentication rejection (not merely a nonzero exit).
3. Record ONLY the principal identity, the account, request status, RequestID
   and the classification — NEVER the AK/SK or the Authorization header.
4. Any ambiguous / unattributable / source-indeterminate result ⇒ R3b = FAIL.
   In that case DO NOT proceed to revoke the old key; stop and investigate.
   Presence ≠ authentication identity; these are two separate checks.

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

### Step 3c — R3b execution plan (REVISED DRAFT v4 — NOT authorized to execute)

Status: REVISED DRAFT v4. No GO for execution. Do NOT run STS until this plan is
approved verbatim by the owner (v4 fixes the three findings from review of
v3/bf50b22: unused-STS-result, fake-alt-flag, insufficient-ECS-proof).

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

-----------------------------------------------------------------------
CONNECTED EXECUTION CHAIN (all tests, one path; TEST_CASE as argv)
-----------------------------------------------------------------------
r3b_outer.sh -> (bws -o none run, injects TF_VAR_*) -> r3b_test.sh "$TEST_CASE"
`r3b_test.sh` is the DIRECT child of `bws run` (receives the injected variables),
performs test transform + source isolation + mapping, then invokes the pinned
`bp`, captures the result into SECURE private files, and runs
`r3b_classify.sh` on that captured response. TEST_CASE is argv, not env (safe,
cannot collide with `set -u`).

r3b_outer.sh (ALL tests start here; value-safe):
```sh
#!/bin/sh
set -u
TEST_CASE="${1:?usage: r3b_outer.sh <T1|T2|T3|T4|T5|T6>}"
case "$TEST_CASE" in T1|T2|T3|T4|T5|T6) : ;; *) echo "bad TEST_CASE"; exit 2 ;; esac
BWS=/home/user/.hermes/tools/bws-2.0.0-linux-x64/bws
R3B_TEST=/home/user/.hermes/profiles/coding/cache/scratch/r3b_test.sh
"$BWS" -o none run --project-id 459cc41f-c374-45f7-94f2-b501005cb038 -- \
  "$R3B_TEST" "$TEST_CASE"
exit $?
```

r3b_test.sh "$TEST_CASE" (direct child of bws; secure capture; the ONLY place
TF_VAR_* are read):
```sh
#!/bin/sh
set -u
TEST_CASE="${1:?usage: r3b_test.sh <T1..T6>}"
case "$TEST_CASE" in T1|T2|T3|T4|T5|T6) : ;; *) exit 2 ;; esac
BP=/home/user/.hermes/profiles/coding/cache/scratch/bp-verify/bp
CLS=/home/user/.hermes/profiles/coding/cache/scratch/r3b_classify.sh
echo "test_case=$TEST_CASE"

# --- T1: use injected (valid new key).
# --- T2/T4: unset both AFTER bws injected them. T3/T5: override with non-secret
#     invalid literals. All after injection (R2).
case "$TEST_CASE" in
  T2|T4) unset TF_VAR_byteplus_access_key TF_VAR_byteplus_secret_key ;;
  T3|T5) TF_VAR_byteplus_access_key="INVALID_AK_NOT_A_SECRET"
          TF_VAR_byteplus_secret_key="INVALID_SK_NOT_A_SECRET" ;;
esac

# --- map, AFTER the transform.
export BYTEPLUS_ACCESS_KEY="${TF_VAR_byteplus_access_key:-}"
export BYTEPLUS_SECRET_KEY="${TF_VAR_byteplus_secret_key:-}"
export BYTEPLUS_REGION="ap-southeast-1"

# --- clear every alternative provider signal (unset, not ""), enumerated.
unset BYTEPLUS_PROFILE BYTEPLUS_CLI_PROFILE
unset BYTEPLUS_CLI_CONFIG_FILE BYTEPLUS_FILE_PATH
unset BYTEPLUS_SESSION_TOKEN
unset BYTEPLUS_OIDC_TOKEN_FILE BYTEPLUS_OIDC_ROLE_TRN BYTEPLUS_OIDC_ROLE_SESSION_NAME
unset BYTEPLUS_OIDC_ROLE_POLICY BYTEPLUS_OIDC_STS_ENDPOINT
unset BYTEPLUS_ECS_ROLE_NAME
unset AWS_CONTAINER_CREDENTIALS_FULL_URI AWS_CONTAINER_CREDENTIALS_RELATIVE_URI
unset AWS_WEB_IDENTITY_TOKEN_FILE

# --- SECURE capture: per-process private dir (mode 700), owned by the running
#     user, files mode 600, never a fixed /tmp path; cleaned by trap on EVERY
#     exit path including bp failure (fix for the /tmp/r3b.out defect).
export HOME="$(mktemp -d /tmp/r3b.XXXXXX)"
chmod 700 "$HOME"
umask 077
BP_OUT="$HOME/bp.out"; BP_ERR="$HOME/bp.err"
trap 'rm -rf "$HOME"' EXIT INT TERM HUP

# --- value-free presence booleans (as R3a).
[ -n "${TF_VAR_byteplus_access_key:-}" ] && echo "ak_injected=yes" || echo "ak_injected=no"
[ -n "${TF_VAR_byteplus_secret_key:-}" ] && echo "sk_injected=yes" || echo "sk_injected=no"

# --- T4/T5: NO fake sources, NO bare env flag as proof. Run ONLY if a REAL,
#     NON-ADMIN, SEPARATELY-AUTHORIZED test identity is both provisioned AND
#     independently pre-validated, with the evidence recorded. Otherwise
#     NOT TESTABLE (exit 3), never PASS.
case "$TEST_CASE" in
  T4|T5)
    if [ "${R3B_ALT_TESTABLE:-no}" = "yes" ] \
       && [ -s "${R3B_ALT_VALIDATED_EVIDENCE:-/dev/null}" ]; then
      echo "fallback_test=ARMED  (real non-admin alt identity + validated evidence present)"
    else
      echo "fallback_test=NOT_TESTABLE_ALT_IDENTITY_NOT_PROVISIONED_OR_UNVALIDATED"
      exit 3
    fi ;;
esac

# --- T6 (ECS): recorded as a separate observation; does NOT gate T1-T3.
#     A raw HTTP probe does NOT prove the SDK ECS provider is disabled; see the
#     T6 section below. This line only snapshots IMDS reachability for the record.

# --- STS identity call — CAPTURE, do not echo raw body.
"$BP" sts GetCallerIdentity --region ap-southeast-1 --output json \
  >"$BP_OUT" 2>"$BP_ERR"
RCF=$?

# --- CLASSIFY the captured response (never pass-through a nonzero bp as green).
"$CLS" "$TEST_CASE" "$RCF" "$BP_OUT" "$BP_ERR"
cls_rc=$?
echo "r3b_classified_rc=$cls_rc"
exit "$cls_rc"
```

r3b_classify.sh "$TEST_CASE" "$rc" "$out" "$err" (RESULT CLASSIFIER — the exit
code is the classification; a nonzero `bp` never maps to PASS unless the
classifier found an attributable BytePlus auth-rejection code):

```sh
#!/bin/sh
set -u
TEST_CASE="$1"; RCF="$2"; OUT="$3"; ERR="$4"
# Exit codes: 0=PASS, 1=FAIL, 2=INCONCLUSIVE, 3=NOT_TESTABLE.
fail(){ echo "classified=FAIL:$1"; exit 1; }
inc (){ echo "classified=INCONCLUSIVE:$1"; exit 2; }
nt  (){ echo "classified=NOT_TESTABLE:$1"; exit 3; }

# --- Parse WITHOUT printing the raw body. Extract only a code/field signal.
#     BytePlus auth-rejection code set (pinned against the CLI schema before GO):
#       SignatureDoesNotMatch, InvalidAccessKey, InvalidAccessKeyId,
#       AccessDenied, InvalidSignature, InvalidCredential, MissingAccessKeyId
ERRCODE=$(grep -oE \
  'SignatureDoesNotMatch|InvalidAccessKeyId?|AccessDenied|InvalidSignature|\
   InvalidCredential|MissingAccessKeyId' "$OUT" "$ERR" 2>/dev/null | head -1)
#     Local / infra errors that are NOT attributable to identity rejection:
LOCAL=$(grep -oiE \
  'resolve|getaddrinfo|no such host|connection (refused|timed out)|tls|certificate|\
   unreachable|dns|name or service|parse error|unexpected token|no such file|command not found' \
  "$OUT" "$ERR" 2>/dev/null | head -1)

case "$TEST_CASE" in
  T1)
    [ "$RCF" -ne 0 ] && fail "T1 rc=$RCF (nonzero, unclassified)"
    # Only with rc=0 do we read principal/account; field names pinned to the
    # CLI schema before GO. Fail closed if the expected key is absent.
    PRINC=$(awk '/principal|Principal|"UserName"|"Name"/{print}' "$OUT" | head -1)
    ACCT=$(awk '/account|Account|"AccountId"|"ID"/{print}' "$OUT" | head -1)
    [ -z "$PRINC" ] && inc "T1 unparseable/empty principal (schema mismatch?)"
    # expected principal contains adf-bootstrap-admin
    case "$PRINC" in
      *adf-bootstrap-admin*)
        [ -n "$ACCT" ] && { echo "classified=PASS:T1 principal=adf-bootstrap-admin account=$ACCT"; exit 0; } \
                     || fail "T1 account missing"
        ;;
      *) fail "T1 principal does not match adf-bootstrap-admin" ;;
    esac
    ;;
  T2|T3)
    [ "$RCF" -eq 0 ] && fail "$TEST_CASE succeeded with usable credentials (not fail-closed)"
    [ -n "$ERRCODE" ] && { echo "classified=PASS:$TEST_CASE auth-rejection=$ERRCODE"; exit 0; }
    [ -n "$LOCAL"  ] && inc "$TEST_CASE local/infra error (not attributable): $LOCAL"
    inc "$TEST_CASE nonzero rc=$RCF with no attributable BytePlus auth-rejection code"
    ;;
  T4|T5)
    nt "T4/T5 require separately-authorized validated non-admin identity"
    ;;
  T6)
    nt "T6 is a separate work package; reported independently, does not gate T1-T3"
    ;;
  *) inc "unknown test case $TEST_CASE" ;;
esac
```

-----------------------------------------------------------------------
FIX 1 — STS result is CLASSIFIED, never silently dropped (zero-defect)
-----------------------------------------------------------------------
- `bp` output is captured into per-process mode-700 dir + mode-600 files
  (`$HOME/bp.out`, `$HOME/bp.err`), created under a fresh `mktemp -d /tmp/r3b.XXXXXX`
  owned by the running user, `umask 077`, removed by the EXIT/INT/TERM/HUP trap on
  every path. No shared or fixed `/tmp/r3b.out`; no raw body ever printed.
- `r3b_classify.sh` parses the captured response and converts it to the exit
  code: 0=PASS, 1=FAIL, 2=INCONCLUSIVE, 3=NOT_TESTABLE. `r3b_test.sh` exits with
  that code. A nonzero `bp` never becomes PASS; a green exit is only ever the
  classifier's explicit decision.
- T1 requires rc=0 AND a parseable principal matching `adf-bootstrap-admin` AND a
  non-empty account. Unparseable => INCONCLUSIVE (fail-closed, schema is pinned
  before GO).
- T2/T3 require an ATTRIBUTABLE BytePlus auth-rejection code (SignatureDoesNotMatch
  / InvalidAccessKey(Id) / AccessDenied / InvalidSignature / InvalidCredential /
  MissingAccessKeyId). Local config / network / TLS / DNS / CLI errors =>
  INCONCLUSIVE. Exact code set + field names are pinned against the installed
  CLI's `--output json` schema in a review step before the first run (zero green
  from a wrong schema).
- Value-redaction: only booleans, the classifier decision, the principal/account
  (T1) and the attributed error code (T2/T3) appear; never the raw response, AK,
  SK, Authorization header, BWS token, env values or CLI-profile secrets.

-----------------------------------------------------------------------
FIX 2 — T4/T5: alternative source requires REAL provisioned identity + evidence
-----------------------------------------------------------------------
- A bare `R3B_ALT_TESTABLE=yes` is NOT proof. T4/T5 are gate-kept by BOTH
  `R3B_ALT_TESTABLE=yes` AND a non-empty `R3B_ALT_VALIDATED_EVIDENCE` file whose
  presence/validity is itself part of the recorded evidence. That evidence is
  produced by an INDEPENDENT, SEPARATELY-AUTHORIZED work package that:
  (a) provisions a real NON-ADMIN OIDC or CLI test identity (never an admin
      identity; never reads or exposes other credentials),
  (b) validates that identity itself (a signed request under it returns ITS OWN
      expected principal) — this is the provider-attribution evidence,
  (c) configures that identity into the isolated environment,
  (d) proves the SDK actually attempted that provider (observable error/principal
      trace distinct from the env-credential path).
- Until those preconditions are truly satisfied, T4/T5 = NOT TESTABLE (exit 3),
  not PASS, and not silently skipped into green. This is not weakened to make a
  suite green.

-----------------------------------------------------------------------
FIX 3 — T6 (ECS): separated, evidence-based, NOT a gating conclusion
-----------------------------------------------------------------------
- A plain HTTP reachability probe of 169.254.169.254 does NOT prove the BytePlus
  SDK ECS provider is available or unavailable (proxy/route/container isolation
  skew it; HTTP 200 does not mean a working credential interface; failure does not
  mean the provider is disabled).
- Therefore T6 is an INDEPENDENT provider-verification work package with its own
  scope, probe method (the SDK's actual metadata request path/protocol) and
  evidence. It is REPORTED SEPARATELY from T1-T3.
- T1/T2/T3 do NOT automatically acquire an "ECS excluded" conclusion. At most, the
  isolated env + unattributable local check means ECS did not supply the credential
  for that run — a run-level observation, not a provider exclusion proof.
- If ECS cannot be proven excluded, T6 = NOT TESTABLE, and any subsequent claim of
  "credential-source isolation proven" must say so explicitly rather than
  inheriting it from T1-T3.

-----------------------------------------------------------------------
Decision table (every row is an output of r3b_classify.sh)
-----------------------------------------------------------------------
| Test | Env creds after inject | Alternative | Decision rule (classifier) |
|---|---|---|---|
| T1 | valid (unchanged) | none | rc0 AND principal=adf-bootstrap-admin AND account present => PASS; else FAIL; unparseable => INCONCLUSIVE |
| T2 | unset in child | none | BytePlus auth-rejection code (SignatureDoesNotMatch/InvalidAccessKey/AccessDenied/...) => PASS; STS success => FAIL; local config/network/TLS/DNS/CLI error => INCONCLUSIVE |
| T3 | invalid literal pair | none | same as T2 |
| T4 | unset in child | REAL non-admin alt identity (separately authorized + pre-validated + evidence present) | attributable fallback observed => record+classify; source unidentifiable => INCONCLUSIVE; alt not provisioned/validated => NOT TESTABLE (exit 3) |
| T5 | invalid literal pair | REAL non-admin alt identity | same as T4 |
| T6 | n/a | ECS metadata provider | separate work package; provable => record; else NOT TESTABLE; never gates T1-T3 |

Exit-code contract: 0=PASS, 1=FAIL, 2=INCONCLUSIVE, 3=NOT_TESTABLE.

Evidence schema (two classes, never merged):
- Local isolation: test_case_id, timestamp (UTC), pinned_binary_sha256, build
  commit, env snapshot (which BYTEPLUS_/AWS_CONTAINER_* were set vs unset, masked),
  test-case transform applied (T2/T3/T4/T5), alternative provisioned + validated +
  evidence path (T4/T5), capture dir perms (0700/0600), rc, classifier exit,
  value-free per-variable non-empty booleans.
- Remote identity (T1): test_case_id, timestamp, byteplus_account_id, PRINCIPAL as
  returned by BytePlus, RequestID, HTTP status / error code.
- NEVER recorded: raw response body, AK, SK, Authorization header, BWS token,
  full env values, OIDC token file content, CLI profile secrets.

Failure policy (binding): identity mismatch, credential-source ambiguity /
INCONCLUSIVE, ambiguous or unattributable result ⇒ R3b = FAIL. Old key is NOT
revoked on failure. R3b PASS requires: T1 PASS (identity) AND T2/T3 PASS
(attributable fail-closed). T4/T5/T6 are separate work packages; T4/T5 NOT
TESTABLE and T6 NOT TESTABLE are recorded as such and NEVER upgraded to PASS;
they do not make the identity result cleaner than it is. On any PASS, old-key
revocation is STILL a separate authorized action (Step 4) followed by audit
review.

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
