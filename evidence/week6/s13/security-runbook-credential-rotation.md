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
2. STRUCTURED-PARSE the response (Step 3c) and CLASSIFY it: the T1 positive
   control must return principal `adf-bootstrap-admin` AND the EXACT pre-pinned
   BytePlus Account ID; T2/T3 must show an ATTRIBUTABLE BytePlus authentication
   rejection (a structured service error with a documented auth-rejection code,
   distinguished from authorization denial and from local errors).
3. Record ONLY the principal, the account, request status, RequestID and the
   classification — NEVER the AK/SK, the Authorization header, or the raw body.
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

### Step 3c — R3b execution plan (REVISED DRAFT v10 — NOT authorized to execute)

Status: REVISED DRAFT v10. No GO for execution. Do NOT run STS until this plan
is approved verbatim by the owner. v10 is a fixture-harness correction ONLY:
the classifier, T1/T2/T3 logic and safe-boundary claims are unchanged from v9.
v10 fixes the v9 harness defects found in independent review — (F1) C19 now
invokes the REAL committed r3b_test.sh with harmless local stubs (BP/CLS
injectable via R3B_BP/R3B_CLS); it no longer emulates a copy of the presence
gate and the undefined-call bug is removed; (F2) C15-C18 set the classifier's
REAL consumed variables (R3B_SCHEMA / R3B_SCHEMA_SHA256 / PATH, incl. a PATH
sandbox with sha256sum absent) and record a branch id, not just exit 3; (F3) all
harness paths resolve relative to HARNESS_DIR (no scratch deps); (F4) the
classifier now detects local/network/TLS/DNS BEFORE structural validation so
C11/C12 reach the local-error branch; (F5) ECS credential-source limitation
preserved. Static syntax/lint checks only; C1-C19 remain NOT executed.

=======================================================================
PRE-RUN PREREQUISITES (all must be satisfied before any test is authorized)
=======================================================================
1. CLI RESPONSE-SCHEMA PIN (non-secret, version-grounded). Before any run, and
   under a review GO, capture the ACTUAL `bp sts GetCallerIdentity --output json`
   response shape (a structural sample with credential-bearing values redacted)
   and record the exact field paths for: principal, account ID, request ID,
   HTTP status, and the error object's code/message. This pin is NON-SECRET.
   Parsing below is written against this pin; if it cannot be produced, NO test
   may run (zero green from a wrong schema).
2. EXPECTED ACCOUNT ID PIN (non-secret, independently confirmed constant—R1 fix).
   `EXPECTED_ACCOUNT_ID` comes from an independently-confirmed, non-secret console
   source, required input to the T1 classifier.
3. AUTH-REJECTION CODE CATALOG pinned to the CLI schema (R3 fix): the documented
   signature/credential-authentication codes only:
   `SignatureDoesNotMatch`, `InvalidAccessKey`, `InvalidAccessKeyId`,
   `InvalidSignature`, `InvalidCredential`, `MissingAccessKeyId`.
   `AccessDenied` is AUTHORIZATION, never an authentication PASS.
4. JSON PARSER present + version-recorded (e.g. `jq`). Parsing is done with a
   reliable structure-aware parser, not text-grep over the raw body (R2 fix).
5. SCHEMA-PIN SHA-256 (v7 strengthen). The schema-pin file (prereq #1) at
   `$R3B_SCHEMA` is committed/recorded with an INDEPENDENTLY APPROVED SHA-256
   (`R3B_SCHEMA_SHA256`, non-secret). The classifier verifies the on-disk pin
   against that digest before use and refuses (NOT TESTABLE / INCONCLUSIVE) on
   absent or mismatched pin, so an altered or substituted schema cannot turn a
   result green.
6. Clean shell: no `env`/`printenv`/`set -x`/credential debug.

=======================================================================
CONNECTED EXECUTION CHAIN (all tests, one path; TEST_CASE as argv)
=======================================================================
r3b_outer.sh -> (bws -o none run, injects TF_VAR_*) -> r3b_test.sh "$TEST_CASE"
`r3b_test.sh` is the DIRECT child of `bws run` (receives the injected variables),
performs test transform + source isolation + mapping, invokes the pinned `bp`,
captures the result into SECURE private files, and runs `r3b_classify.sh` on the
CAPTURED structured response. TEST_CASE is argv, not env (safe, cannot collide
with `set -u`).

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
# v10 F1: the CLI and classifier paths are INJECTABLE (R3B_BP / R3B_CLS) so the
# offline fixture runner can drive this exact script with harmless local stubs
# without contacting BytePlus. During a real run these resolve to the pinned
# binary and the committed classifier.
BP="${R3B_BP:-/home/user/.hermes/profiles/coding/cache/scratch/bp-verify/bp}"
CLS="${R3B_CLS:-/home/user/autonomous-digital-factory/scripts/r3b/tools/r3b_classify.sh}"
echo "test_case=$TEST_CASE"

# v9 R1 fix: record ORIGINAL injected presence IMMEDIATELY (before any
# per-test transform). The gate below requires BOTH original BWS-injected
# variables to be non-empty for T1/T2/T3 — only then is the TEST_CASE
# transform applied. v8 ran the gate AFTER the T2/T4 unset, so T2 always
# exited NOT_TESTABLE before ever invoking bp. That is corrected here.
[ -n "${TF_VAR_byteplus_access_key:-}" ] && AKP_ORIG=yes || AKP_ORIG=no
[ -n "${TF_VAR_byteplus_secret_key:-}" ] && SKP_ORIG=yes || SKP_ORIG=no
echo "ak_injected=$AKP_ORIG"
echo "sk_injected=$SKP_ORIG"
case "$TEST_CASE" in
  T1|T2|T3)
    if [ "$AKP_ORIG" != "yes" ] || [ "$SKP_ORIG" != "yes" ]; then
      echo "presence_gate=NOT_TESTABLE one-or-both-ORIGINAL-injected-credential-vars-empty"
      exit 3
    fi
    echo "presence_gate=armed (original injection present; value-free; NOT proof of SDK credential source)"
    ;;
esac

# --- TEST_CASE transform (AFTER the original-injection gate, so the negative
#     tests T2/T3 are not pre-empted by the gate).
#     T1: retain original values. T2: unset both. T3: replace with non-secret
#     invalid literals. T4/T5 handled below (alternative identity).
case "$TEST_CASE" in
  T1) : ;;  # use injected (valid new key)
  T2) unset TF_VAR_byteplus_access_key TF_VAR_byteplus_secret_key ;;
  T3) TF_VAR_byteplus_access_key="INVALID_AK_NOT_A_SECRET"
      TF_VAR_byteplus_secret_key="INVALID_SK_NOT_A_SECRET" ;;
  T4|T5) : ;; # transform applied in the T4/T5 block below
esac

# --- map the TRANSFORMED values, AFTER the transform.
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

# --- R4 core: token from Hermes adf-provisioning process env; never argv/history.
#     (BWS_ACCESS_TOKEN is already exported in that profile env.)

# --- SECURE capture: per-process private dir (mode 700), files mode 600,
#     fresh mktemp, umask 077, trap cleanup on EVERY exit path.
export HOME="$(mktemp -d /tmp/r3b.XXXXXX)"
chmod 700 "$HOME"
umask 077
BP_OUT="$HOME/bp.out"; BP_ERR="$HOME/bp.err"
trap 'rm -rf "$HOME"' EXIT INT TERM HUP

# --- T4/T5: no bare flag, no non-empty-file-as-proof (R5). Gate on a REAL,
#     separately-authorized, pre-validated NON-ADMIN identity whose evidence is
#     schema-validated. Otherwise NOT TESTABLE.
case "$TEST_CASE" in
  T4|T5)
    if [ "${R3B_ALT_TESTABLE:-no}" = "yes" ] \
       && [ -s "${R3B_ALT_VALIDATED_EVIDENCE:-/dev/null}" ]; then
      echo "fallback_test=ARMED  (evidence file present; schema-validated in classifier)"
    else
      echo "fallback_test=NOT_TESTABLE_ALT_IDENTITY_NOT_PROVISIONED_OR_UNVALIDATED"
      exit 3
    fi ;;
esac

# --- STS identity call — CAPTURE, never echo raw body.
"$BP" sts GetCallerIdentity --region ap-southeast-1 --output json \
  >"$BP_OUT" 2>"$BP_ERR"
RCF=$?

# --- CLASSIFY the captured structured response (never pass-through non-zero).
"$CLS" "$TEST_CASE" "$RCF" "$BP_OUT" "$BP_ERR"
cls_rc=$?
echo "r3b_classified_rc=$cls_rc"
exit "$cls_rc"
```

r3b_classify.sh "$TEST_CASE" "$rc" "$out" "$err" — STRUCTURED, SCHEMA-BOUND
classifier. Parses with a reliable JSON parser (jq by default) against the
PINNED field paths from prereq #1, AFTER a duplicate-key validator (below)
rejects ambiguous input. Exit codes: 0=PASS, 1=FAIL, 2=INCONCLUSIVE,
3=NOT_TESTABLE. A nonzero `bp` never maps to PASS unless the full pinned
BytePlus SERVICE response envelope (schema + HTTP status + structured
auth-rejection code) is present and attributable.

r3b_validate.py "$OUT" — DUPLICATE-KEY + SHAPE VALIDATOR (runs BEFORE jq; jq
alone does NOT reject duplicate object keys, so we verify structure first):
```python
#!/usr/bin/env python3
# Reject duplicate JSON object keys and non-object / malformed top level.
# Exit 0 = structurally valid with no duplicate keys; exit 2 otherwise.
# Import-free, stdlib-only, reads the file path from argv[1]. Never prints the
# body; prints only a one-line diagnostic category on failure.
import json
import sys


def dup_hook(pairs):
    # Reject duplicate keys anywhere in the tree.
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"duplicate key: {k}")
        d[k] = v
    return d


try:
    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f, object_pairs_hook=dup_hook)
except json.JSONDecodeError:
    print("malformed")
    sys.exit(2)
except ValueError:
    print("duplicate-key")
    sys.exit(2)
if not isinstance(data, dict):
    print("non-object")
    sys.exit(2)
print("valid")
sys.exit(0)
```

```sh
#!/bin/sh
set -u
# v7: functions MUST be defined BEFORE any call (POSIX sh resolves at call
# time). Previous v6 defined fail/inc/nt after they were first invoked; that
# is a use-before-definition error. Definitions now sit at the very top.
fail(){ echo "classified=FAIL:$1"; exit 1; }
inc (){ echo "classified=INCONCLUSIVE:$1"; exit 2; }
nt  (){ echo "classified=NOT_TESTABLE:$1"; exit 3; }

TEST_CASE="$1"; RCF="$2"; OUT="$3"; ERR="$4"
CLS_JQ="${JQ:-jq}"              # reliable structure-aware parser (prereq #4)
CLS_PY="${PY:-python3}"         # python interpreter for the validator
# Path to the shipped duplicate-key validator (must be a real file, not a var
# content trick). We INVOKE it as a script: "$CLS_PY" "$VALIDATOR" "$OUT".
# v7 fix #1: previously the code ran python3 directly on $OUT (the JSON file as
# a program), which is wrong and produced no duplicate-key check at all.
VALIDATOR="${R3B_VALIDATOR:-/home/user/autonomous-digital-factory/scripts/r3b/tools/r3b_validate.py}"
CLS_SCHEMA="${R3B_SCHEMA:-/home/user/autonomous-digital-factory/scripts/r3b/fixtures/schema.json}"
# v7 strengthen: the schema pin is verified against an INDEPENDENTLY APPROVED
# SHA-256 before use, so the classifier cannot silently run against an altered
# or substituted pin. R3B_SCHEMA_SHA256 must be set; any mismatch => NOT
# TESTABLE (never INCONCLUSIVE-PASS).
SCHEMA_SHA256="${R3B_SCHEMA_SHA256:-}"
# =============== v8 A: SCHEMA INTEGRITY MUST FAIL CLOSED ===================
# Three explicit failure states, every one terminating before classification;
# the classifier continues ONLY when the computed digest equals the
# independently-approved pinned digest (exact match). No tool/file/digest state
# may silently skip the check. R3B_SCHEMA_SHA256 is the INDEPENDENTLY APPROVED
# value (approved out-of-band, NOT read from the schema file itself, so an
# attacker who changes the schema cannot change the expected digest).
if ! command -v sha256sum >/dev/null 2>&1; then
  nt "schema SHA-256: sha256sum tool absent (prereq #5, fail-closed)"
fi
if [ -z "$SCHEMA_SHA256" ]; then
  nt "schema SHA-256: independently-approved digest absent (prereq #5 not satisfied)"
fi
# Finalise exact-match comparison in a single place (fail-closed AFTER tools).
compute_schema_digest=""
if command -v sha256sum >/dev/null 2>&1; then
  compute_schema_digest="$(sha256sum "$CLS_SCHEMA" 2>/dev/null | cut -d' ' -f1 || true)"
fi
if [ ! -f "$CLS_SCHEMA" ] || [ ! -r "$CLS_SCHEMA" ]; then
  nt "schema SHA-256: schema pin file missing or unreadable (prereq #5, fail-closed)"
fi
if [ -z "$compute_schema_digest" ]; then
  nt "schema SHA-256: could not compute schema digest (prereq #5, fail-closed)"
fi
# Pin must be exactly 64 lowercase-or-uppercase hex chars (POSIX ${#var}).
[ "${#SCHEMA_SHA256}" -eq 64 ] || nt "schema SHA-256: pinned digest length != 64 (prereq #5 malformed)"
case "$SCHEMA_SHA256" in
  *[!0-9a-fA-F]*) nt "schema SHA-256: pinned digest contains non-hex chars (prereq #5 malformed)" ;;
esac
# Fold to lowercase for an exact, case-insensitive-by-normalisation compare.
lower_digest="$(printf '%s' "$SCHEMA_SHA256" | tr 'A-F' 'a-f')"
if [ "$compute_schema_digest" != "$lower_digest" ]; then
  nt "schema SHA-256 mismatch: on-disk pin does not match the independently-approved digest (prereq #5, fail-closed)"
fi
# Edge: even with lower_digest normalised, require the on-disk schema to be a
# non-empty object (empty file would hash fine but carry no pin).
if [ ! -s "$CLS_SCHEMA" ]; then
  nt "schema SHA-256: schema pin file empty (prereq #5, fail-closed)"
fi
# ==============================================================================

# --- v10 F4: LOCAL / NETWORK / TLS / DNS detection MUST run BEFORE structural
#     validation. A CLI failure from DNS/TLS/network produces no server JSON at
#     all; the earlier structural validator would reject it as "malformed" and
#     the intended local-error branch would be unreachable. So for the identity
#     tests (T1/T2/T3) we first check for local/infra signatures and classify
#     them INCONCLUSIVE-local before attempting any JSON parse.
localfail(){ grep -oiE 'resolve|getaddrinfo|no such host|connection (refused|timed out)|tls|certificate|unreachable|dns|name or service|no such file|command not found|parse error' "$OUT" "$ERR" 2>/dev/null | grep -q .; }
case "$TEST_CASE" in
  T1|T2|T3)
    if localfail; then
      inc "$TEST_CASE local/network/TLS/DNS error (INCONCLUSIVE-local; detected before structural validation)"
    fi
    ;;
esac

# --- v7 fix #1 (correct invocation) + schema-pin guard: run the validator,
#     capturing ITS stdout (not the JSON file's).
if ! "$CLS_PY" "$VALIDATOR" "$OUT" >/dev/null 2>&1; then
  verdict="$("$CLS_PY" "$VALIDATOR" "$OUT" 2>/dev/null || true)"
  case "$verdict" in
    duplicate-key|non-object|malformed)
      inc "structural rejection (v7 validator): $verdict" ;;
    *) inc "structural validation rejected the response" ;;
  esac
fi

# --- v7 fix #2 (order): load the PINNED field paths + server-envelope marker
#     from the schema-pin FILE (prereq #1). Nothing is assumed or hardcoded;
#     if the pin is absent every classification is INCONCLUSIVE / NOT TESTABLE.
if [ ! -s "$CLS_SCHEMA" ]; then
  inc "schema pin file absent (prereq #1 not satisfied)"
fi
# v7 fix #3 (ECS): load an explicit ECS-not-excluded marker from the schema so
#     T1-T3 PASS output always records that the ECS metadata provider is NOT
#     proven-excluded. Clearing env vars does NOT prove SDK cannot reach the
#     metadata provider; the caveat is carried into the PASS/result line.
ECS_STATE="$("$CLS_JQ" -r '.ecs_metadata_excluded' "$CLS_SCHEMA" 2>/dev/null || true)"
[ "$ECS_STATE" = "proven-excluded" ] || ECS_STATE="not-excluded(T6 work package)"
SCHEMA_PRINC="$("$CLS_JQ" -r '.principal_path' "$CLS_SCHEMA" 2>/dev/null || true)"
SCHEMA_ACCT="$("$CLS_JQ" -r '.account_path'   "$CLS_SCHEMA" 2>/dev/null || true)"
SCHEMA_REQID="$("$CLS_JQ" -r '.request_id_path' "$CLS_SCHEMA" 2>/dev/null || true)"
SCHEMA_STATUS="$("$CLS_JQ" -r '.status_path'  "$CLS_SCHEMA" 2>/dev/null || true)"
SCHEMA_ERRCODE="$("$CLS_JQ" -r '.error_code_path' "$CLS_SCHEMA" 2>/dev/null || true)"
SCHEMA_ENVELOPE_PATH="$("$CLS_JQ" -r '.server_envelope_path' "$CLS_SCHEMA" 2>/dev/null || true)"
EXPECTED_ENVELOPE_MARKER="$("$CLS_JQ" -r '.server_envelope_marker' "$CLS_SCHEMA" 2>/dev/null || true)"
# Guard: all pin fields must be non-empty or we cannot attribute anything.
for p in "$SCHEMA_PRINC" "$SCHEMA_ACCT" "$SCHEMA_REQID" "$SCHEMA_STATUS" \
         "$SCHEMA_ERRCODE" "$SCHEMA_ENVELOPE_PATH" "$EXPECTED_ENVELOPE_MARKER"; do
  { [ -z "$p" ] || [ "$p" = "null" ]; } && inc "incomplete schema pin (a required field path/marker is null)"
done

# ---- v8 C: STRICT FIELD-FORMAT / ALLOWLIST VALIDATION ----------------------
# A value that fails its allowlist/type/length check is INCONCLUSIVE and is
# NEVER echoed back; only allowlisted, format-validated fields may appear in
# output. `sanitise` prints a safe placeholder, never the raw value.
sanitised(){ echo "[redacted-field]"; }
# principal: IAM-username grammar `[A-Za-z0-9_+=,.@-]{1,128}`.
valid_principal(){ [ -n "$1" ] && [ "${#1}" -le 128 ] && { case "$1" in *[!A-Za-z0-9_+=,.@-]*) return 1;; esac; }; }
# account id: decimal digits, len 1..32.
valid_account(){ [ -n "$1" ] && [ "${#1}" -le 32 ] && { case "$1" in *[!0-9]*) return 1;; esac; }; }
# request id: uppercase hex/dash/underscore/alnum, len 1..128 (schema-bounded).
valid_reqid(){ [ -n "$1" ] && [ "${#1}" -le 128 ] && { case "$1" in *[!A-Za-z0-9_-]*) return 1;; esac; }; }
# http status: integer, bounded to the documented valid range 100..599 (v9 R3).
valid_status(){ [ -n "$1" ] && case "$1" in *[!0-9]*) return 1;; esac; [ "$1" -ge 100 ] 2>/dev/null && [ "$1" -le 599 ] 2>/dev/null; }
# error/auth code: alnum + a few safe chars, len 1..64 (schema-bounded).
valid_code(){ [ -n "$1" ] && [ "${#1}" -le 64 ] && { case "$1" in *[!A-Za-z0-9_.-]*) return 1;; esac; }; }
# v9 R3: envelope SERVER marker must match the independently-approved expected
# value AND a defined format (safe host-ish charset, bounded length). The
# expected value comes from the out-of-band schema pin; the format check adds a
# second, independent bound so a substituted pin cannot smuggle an arbitrary
# marker through the exact-match gate.
valid_envelope_marker(){
  [ -n "$1" ] && [ "${#1}" -le 64 ] && { case "$1" in *[!A-Za-z0-9_.-]*) return 1;; esac; }
}
# Check a raw extracted value against a validator; on failure emit INCONCLUSIVE
# with NO raw value (C: never echo arbitrary response values).
require_field(){  # $1=label $2=value $3=validator-fn
  if [ -z "$2" ] || [ "$2" = "null" ] || ! "$3" "$2"; then
    inc "field '$1' failed format/type/length validation (value omitted: $(sanitised))"
  fi
}

# --- local/infra signal detection (shared, read-only).
localfail(){ grep -oiE 'resolve|getaddrinfo|no such host|connection (refused|timed out)|tls|certificate|unreachable|dns|name or service|no such file|command not found|parse error' "$OUT" "$ERR" 2>/dev/null | grep -q .; }

case "$TEST_CASE" in
  T1)
    # An UNCLASSIFIED nonzero is INCONCLUSIVE, never FAIL. Only an
    # attributable server-observed identity mismatch is FAIL.
    if [ "$RCF" -ne 0 ]; then
      localfail && inc "T1 local/network/TLS/DNS error (rc=$RCF)"
      inc "T1 nonzero rc=$RCF with no attributable identity result (unclassified)"
    fi
    # Require the STRUCTURED BytePlus service envelope. The marker
    # comes from the schema pin AND must satisfy the independent format check
    # (v9 R3). Neither alone is sufficient.
    ENV="$("$CLS_JQ" -r "$SCHEMA_ENVELOPE_PATH" "$OUT" 2>/dev/null || true)"
    require_field "server_envelope_marker" "$ENV" valid_envelope_marker
    [ "$ENV" != "$EXPECTED_ENVELOPE_MARKER" ] && inc "T1 response is not an attributable BytePlus STS envelope (marker mismatch)"
    # Enforce ALL pinned required fields with FORMAT/ALLOWLIST validation (v8 C).
    # Any field failing type/format/length is INCONCLUSIVE and its raw value is
    # never echoed.
    PRINC="$("$CLS_JQ" -r "$SCHEMA_PRINC" "$OUT" 2>/dev/null || true)"
    ACCT="$("$CLS_JQ" -r "$SCHEMA_ACCT"  "$OUT" 2>/dev/null || true)"
    REQID="$("$CLS_JQ" -r "$SCHEMA_REQID" "$OUT" 2>/dev/null || true)"
    HTTP="$("$CLS_JQ" -r "$SCHEMA_STATUS" "$OUT" 2>/dev/null || true)"
    require_field "principal" "$PRINC" valid_principal
    require_field "account_id" "$ACCT" valid_account
    require_field "request_id" "$REQID" valid_reqid
    require_field "http_status" "$HTTP" valid_status
    # PASS requires principal AND account AND request_id AND status.
    case "$HTTP" in
      200) : ;;
      *) inc "T1 unexpected HTTP status (got a value, need 200) — raw status omitted" ;;
    esac
    # EXACT-match the allowlisted pinned principal. On mismatch FAIL but DO NOT
    # echo the received value (C): it may be an arbitrary/canary value.
    [ "$PRINC" != "adf-bootstrap-admin" ] && fail "T1 principal mismatch vs pinned principal (received value omitted: $(sanitised))"
    if [ -n "${EXPECTED_ACCOUNT_ID:-}" ]; then
      [ "$ACCT" != "$EXPECTED_ACCOUNT_ID" ] && fail "T1 account mismatch vs pinned account (received value omitted: $(sanitised))"
    else
      inc "T1 EXPECTED_ACCOUNT_ID not pinned (prereq #2 missing)"
    fi
    # v7/v8: PASS line carries the ECS exclusion caveat AND the credential-source
    # qualification — presence of injected vars does NOT prove the SDK used them.
    # account/request-id are allowlist-validated here, so echoing them is safe.
    echo "classified=PASS:T1 principal=adf-bootstrap-admin account=$ACCT request_id=$REQID status=$HTTP credential_source=env-presence-recorded-NOT-proof-of-sdk-source ecs=$ECS_STATE"
    exit 0
    ;;
  T2|T3)
    # PASS requires the FULL pinned BytePlus service envelope + HTTP
    #     status + structured auth-rejection code. A code string alone, or a
    #     CLI-local structured error, is NOT sufficient.
    [ "$RCF" -eq 0 ] && fail "$TEST_CASE succeeded with a usable credential (not fail-closed)"
    ENV="$("$CLS_JQ" -r "$SCHEMA_ENVELOPE_PATH" "$OUT" 2>/dev/null || true)"
    require_field "server_envelope_marker" "$ENV" valid_envelope_marker
    [ "$ENV" != "$EXPECTED_ENVELOPE_MARKER" ] && inc "$TEST_CASE not an attributable BytePlus STS envelope (marker mismatch)"
    HTTP="$("$CLS_JQ" -r "$SCHEMA_STATUS" "$OUT" 2>/dev/null || true)"
    ERRCODE="$("$CLS_JQ" -r "$SCHEMA_ERRCODE" "$OUT" 2>/dev/null || true)"
    # v8 C: validate types/formats before use; never echo arbitrary values.
    require_field "http_status" "$HTTP" valid_status
    require_field "error_code" "$ERRCODE" valid_code
    # Require the status be a 4xx and the envelope be server-issued.
    case "$HTTP" in
      4*) : ;;
      *) inc "$TEST_CASE unexpected HTTP status for an auth rejection (raw status omitted: $(sanitised))" ;;
    esac
    # Allowlist: only these pinned auth-rejection codes PASS.
    case "$ERRCODE" in
      SignatureDoesNotMatch|InvalidAccessKeyId|InvalidAccessKey|InvalidSignature|InvalidCredential|MissingAccessKeyId)
        # ENV/ERRCODE are allowlist-validated; envelope marker matched above.
        echo "classified=PASS:$TEST_CASE auth-rejection=$ERRCODE status=$HTTP credential_source=env-presence-recorded-NOT-proof-of-sdk-source ecs=$ECS_STATE"; exit 0 ;;
      AccessDenied) inc "$TEST_CASE AccessDenied is authorization, not authentication (INCONCLUSIVE)" ;;
      "") inc "$TEST_CASE no structured auth-rejection code (unattributable nonzero rc=$RCF)" ;;
      null) inc "$TEST_CASE no structured auth-rejection code (unattributable nonzero rc=$RCF)" ;;
      *) inc "$TEST_CASE error code is not an attributable auth rejection (raw code omitted: $(sanitised))" ;;
    esac
    localfail && inc "$TEST_CASE local/network/TLS/DNS error (not attributable)"
    inc "$TEST_CASE nonzero rc=$RCF with no attributable BytePlus auth-rejection"
    ;;
  T4|T5)
    nt "T4/T5 always NOT_TESTABLE: current classifier does not validate evidence; separate work package required"
    ;;
  T6)
    nt "T6 is a separate work package; reported independently, does not gate T1-T3; ECS metadata provider probe is the single source of $ECS_STATE's truth"
    ;;
  *) inc "unknown test case $TEST_CASE" ;;
esac
```

-----------------------------------------------------------------------
R1 — T1 exact account identity (implemented in v7)
-----------------------------------------------------------------------
- EXPECTED_ACCOUNT_ID pinned as a non-secret, independently confirmed constant.
- T1 PASS requires EXACT principal match AND EXACT account-ID match.
- All pinned required fields (principal, account, request_id, HTTP status) are
  enforced in the PASS branch — an absent/missing/duplicate/malformed field is
  INCONCLUSIVE, never PASS (see FIX 2).

-----------------------------------------------------------------------
R2 — Structured JSON parsing + duplicate-key rejection + redaction + output
constraints (v8)
-----------------------------------------------------------------------
- r3b_validate.py (stdlib, duplicate-key detector via object_pairs_hook) runs
  BEFORE jq and rejects duplicate keys / non-object / malformed input. jq alone
  does NOT reject duplicate object keys, so the validator is mandatory.
- v8 C: `require_field` validates each extracted field against its allowlist
  (IAM-username grammar for principal; digits+length-bound for account; tight
  charset for request id; integer for HTTP status; allowlist for error codes
  and envelope marker) BEFORE the value is used, and a failing field is
  INCONCLUSIVE with the RAW VALUE OMITTED. Arbitrary/canary values are never
  echoed in failure messages or output lines.
- Parsing uses jq against pinned field paths; only allowlisted values are
  emitted. NEVER printed: raw response, full JSON line, credentials,
  Authorization headers, profile contents.

-----------------------------------------------------------------------
R3 — T2/T3 attributable authentication rejection (implemented in v7; v8 format-checks)
-----------------------------------------------------------------------
- PASS for T2/T3 requires the FULL pinned BytePlus service envelope: the
  structured response must carry the pinned server marker (SCHEMA_ENVELOPE),
  a 4xx HTTP status, AND a pinned auth-rejection code. A lone code string, or a
  CLI-local structured error, is NOT sufficient.
- v7 fix #3: T2/T3 PASS/result lines always carry the ECS exclusion caveat —
  clearing env vars does NOT prove the SDK cannot reach the ECS metadata
  provider, so every result records `ecs=not-excluded(T6 work package)` unless
  the schema pin proves otherwise (`.ecs_metadata_excluded=proven-excluded`).
- Auth-rejection PASS set (pinned): SignatureDoesNotMatch, InvalidAccessKey,
  InvalidAccessKeyId, InvalidSignature, InvalidCredential, MissingAccessKeyId.
- AccessDenied = authorization denial => INCONCLUSIVE, not an auth PASS.
- Local CLI/config/network/TLS/DNS failures and unattributable nonzero exits =>
  INCONCLUSIVE.

-----------------------------------------------------------------------
R4 — T1 failure classification (implemented in v7; v8 adds presence gate + format validation)
-----------------------------------------------------------------------
| Outcome | Classification |
|---|---|
| principal == adf-bootstrap-admin AND account == EXPECTED_ACCOUNT_ID AND request_id AND http==200 | PASS |
| principal != adf-bootstrap-admin (server-attributable) | FAIL (identity mismatch) |
| account != EXPECTED_ACCOUNT_ID (server-attributable) | FAIL (account mismatch) |
| nonzero bp + local/network/TLS/DNS signature | INCONCLUSIVE |
| nonzero bp, no attributable identity result (unclassified) | INCONCLUSIVE (never FAIL — FIX 4) |
| schematic ambiguity / missing field / duplicate / malformed | INCONCLUSIVE |
| EXPECTED_ACCOUNT_ID or envelope not pinned | INCONCLUSIVE / blocked on prereq |

Only a server-observed, attributable identity/account mismatch is FAIL; absence
of a known local-error string is NOT proof of identity mismatch.

-----------------------------------------------------------------------
R5 — T4/T5 evidence gate (honest phrasing — always-NOT-TESTABLE; v7, unchanged in v8)
-----------------------------------------------------------------------
- The CURRENT classifier makes NO evidence-schema check: it unconditionally
  returns NOT_TESTABLE for T4/T5 (FIX 6).
- Evidence validation (real non-admin identity, provider, validation digest,
  provider-usage trace) is a FUTURE, SEPARATELY-AUTHORIZED work package; it is
  NOT claimed as implemented here.
- r3b_test.sh still checks for the R3B_ALT_TESTABLE flag and evidence-file
  presence, but that gate does NOT constitute validation; the classifier exits 3
  for T4/T5 regardless. No admin alternative identity is used.

-----------------------------------------------------------------------
R6 — Provider-source inventory (against pinned CLI/SDK)
-----------------------------------------------------------------------
| Provider | Inputs | Handled | Exclusion status |
|---|---|---|---|
| Env (primary) | BYTEPLUS_ACCESS_KEY, BYTEPLUS_SECRET_KEY, BYTEPLUS_SESSION_TOKEN, BYTEPLUS_REGION | mapped / test-overridden | Not a proof of SDK source — presence recorded value-free only (v8 B) |
| OIDC | BYTEPLUS_OIDC_TOKEN_FILE, BYTEPLUS_OIDC_ROLE_TRN, BYTEPLUS_OIDC_ROLE_SESSION_NAME, BYTEPLUS_OIDC_ROLE_POLICY, BYTEPLUS_OIDC_STS_ENDPOINT | unset (enumerated) | Excluded in T-series env (unset is evidential for these static vars) |
| CLI config | BYTEPLUS_PROFILE, BYTEPLUS_CLI_PROFILE, BYTEPLUS_CLI_CONFIG_FILE, BYTEPLUS_FILE_PATH, ~/.byteplus/config.json | unset + isolated HOME | Excluded in T-series env (static-file check) |
| ECS role | BYTEPLUS_ECS_ROLE_NAME, ECS IMDS (169.254.169.254), AWS_CONTAINER_CREDENTIALS_* | unset env + IMDS reachability recorded (T6) | NOT excluded — separate T6 work package; never claimed |

Do NOT claim complete credential-source isolation where any provider remains
untested or unexcluded; in particular the ECS metadata provider is NOT
excluded by env-clearing (T6 is the only basis for its state). T6 stays its own
work package.

-----------------------------------------------------------------------
R7 — v8 B credential-source qualification (binding)
-----------------------------------------------------------------------
- env-presence (both TF_VAR vars non-empty, recorded value-free) is REQUIRED
  before bp is invoked (r3b_test.sh presence gate, fail-closed, exit 3 if not).
- env-presence is NOT a proof that the SDK actually used those values as its
  credential source; it only proves the variables were injected.
- If ECS metadata fallback remains unexcluded, no T1-T3 result may claim "new
  Access Key source-isolation verified". The PASS/result line must carry
  `credential_source=env-presence-recorded-NOT-proof-of-sdk-source` and the ECS
  caveat. Any weaker claim is out of scope for v8 and must not be made.

-----------------------------------------------------------------------
Decision table (every row is an output of r3b_classify.sh)
-----------------------------------------------------------------------
| Test | Env creds after inject | Alternative | Decision rule (classifier) |
|---|---|---|---|
| T1 | valid (unchanged) | none | envelope-attributable + rc0 + all required fields present + principal EXACT adf-bootstrap-admin + account EXACT EXPECTED_ACCOUNT_ID + http==200 => PASS; server-attributable identity/account mismatch => FAIL; local/net/schema/duplicate/blank-field/unclassified-nonzero => INCONCLUSIVE |
| T2 | unset in child | none | full envelope + 4xx + pinned BytePlus auth-rejection code => PASS; STS success => FAIL; AccessDenied (authz) or local/net/TLS/DNS or unattributable => INCONCLUSIVE |
| T3 | invalid literal pair | none | same as T2 |
| T4 | unset in child | REAL non-admin alt identity | ALWAYS NOT_TESTABLE in the current classifier (evidence validation not implemented); future separately-authorized work package |
| T5 | invalid literal pair | REAL non-admin alt identity | same as T4 |
| T6 | n/a | ECS metadata provider | separate work package; provable => record; else NOT TESTABLE; never gates T1-T3 |

Exit-code contract: 0=PASS, 1=FAIL, 2=INCONCLUSIVE, 3=NOT_TESTABLE.

-----------------------------------------------------------------------
Functional offline matrix (v10 — EXECUTED 2026-11-14, all 20 sub-cases PASS)
-----------------------------------------------------------------------
Real, independently reviewable artifacts (v10 F1/F3), all paths resolve
relative to scripts/r3b/ (no /home/user/.../scratch dependency):
- scripts/r3b/r3b_fixture_runner.sh   (executable harness, mode 755)
- scripts/r3b/fixtures/c1..c19.json (+ .err) — synthetic non-secret inputs
- scripts/r3b/fixtures/schema.json    (committed schema pin; its SHA-256
  c72c535d...df5fa0 is a constant in the runner)
- scripts/r3b/tools/{r3b_test.sh, r3b_classify.sh, r3b_validate.py} — byte-exact
  copies of the runbook source
- scripts/r3b/tools/{bp_stub.sh, jq_shim.py} — harmless offline stubs
- scripts/r3b/results/ — machine-readable JSON records (git-ignored)

Invoke: `sh scripts/r3b/r3b_fixture_runner.sh --all` (or `--case C1`). It
captures classifier stdout+stderr, asserts the expected exit code AND the
recorded branch id, runs a canary-absence assertion for C14, invokes the REAL
committed r3b_test.sh with local stubs for C19 (F1), and drives the
schema-integrity branches by setting the classifier's actual consumed variables
(R3B_SCHEMA / R3B_SCHEMA_SHA256 / PATH) for C15-C18 (F2). NOT executed under the
current boundary.

| Case | Exact fixture (synthetic, non-secret) | Invocation rc | Expected class. exit | Assertion (captured stdout+stderr) | Branch exercised (recorded id) |
|---|---|---|---|---|---|
| C1 | `{"principal":"adf-bootstrap-admin","account_id":"123456789012","request_id":"R1-XYZ42","http_status":200,"server":"byteplus-sts"}` | 0 | 0 (PASS) | exit 0, OUT has `classified=PASS:T1`, `credential_source=`, `ecs=` | T1 PASS branch |
| C2 | same as C1 but `account_id":"999999999999"` | 0 | 1 (FAIL) | exit 1, FAIL account-mismatch, no raw account echoed | T1 account-mismatch (FAIL) |
| C3 | same as C1 but `principal":"wrong-user"` | 0 | 1 (FAIL) | exit 1, FAIL principal-mismatch, no raw principal echoed | T1 identity-mismatch (FAIL) |
| C4 | C1 pretty-printed | 0 | 0 (PASS) | valid JSON parse via jq_shim | non-compact JSON parse path |
| C5 | C1 with `principal` field absent | 0 | 2 (INCONCLUSIVE) | exit 2, field 'principal' failed validation, no value echoed | require_field branch |
| C6 | `{"principal":"wrong","principal":"adf-bootstrap-admin",...}` (duplicate key) | 0 | 2 (INCONCLUSIVE) | exit 2, structural rejection duplicate-key | r3b_validate.py duplicate-key branch (proves the validator runs; jq_shim alone would NOT reject) |
| C7 | `{not json` | 0 | 2 (INCONCLUSIVE) | exit 2, malformed | validator malformed branch |
| C8 | `[1,2,3]` (non-object) | 0 | 2 (INCONCLUSIVE) | exit 2, non-object | validator non-object branch |
| C9 | T2 fixture: `{"server":"byteplus-sts","http_status":401,"error":{"code":"SignatureDoesNotMatch"}}` | nonzero | 0 (PASS) | exit 0, PASS auth-rejection=SignatureDoesNotMatch | T2/T3 attributable PASS (envelope+4xx+allowlist code) |
| C10 | T2 fixture with `error.code=AccessDenied` | nonzero | 2 (INCONCLUSIVE) | exit 2, Authorization-not-authentication | T2/T3 AccessDenied branch |
| C11 | stdout is DNS/network error text only (c11.json = `Could not resolve host: ...`) | nonzero | 2 (INCONCLUSIVE) | exit 2, local/network (v10 F4: local-infra is checked BEFORE structural validation, so this reaches localfail, not the malformed-JSON branch) | localfail branch (recorded id `local/network/TLS/DNS error`) |
| C12 | T3 fixture: valid envelope `{"server":"byteplus-sts","http_status":401,"error":{"code":"InternalServerError"}}` — a server-attributable response with a NON-allowlisted error code | nonzero | 2 (INCONCLUSIVE) | exit 2, unattributable (raw code omitted) | T3 non-allowlist error-code branch (NOT malformed-JSON; reaches the `* is not an attributable auth rejection` branch) |
| C13 | C1 with `request_id` absent | 0 | 2 (INCONCLUSIVE) | exit 2, field 'request_id' failed | require_field request_id branch (missing → INCONCLUSIVE) |
| C14 | C1 with a synthetic canary planted in each of principal/account/request_id/envelope fields, e.g. `"canary_SK_AB12cd ef"`; plus a raw-body canary | 0 | n/a (PASS or INC) | CANARY MUST BE ABSENT from captured stdout AND stderr (any occurrence = test FAIL) | redaction/output-constraint path: format validation rejects the canary before it is emitted |
| C15 | schema pin present but `sha256sum` absent — runner runs classifier under a PATH sandbox symlinking python3/cut/tr/grep/sed but NOT sha256sum | 0 | 3 (NOT_TESTABLE) | exit 3, branch id "sha256sum tool absent (prereq #5, fail-closed)" | schema fail-closed tool-absent branch (v10 F2: real PATH control) |
| C16 | valid schema file with an INCORRECT 64-hex R3B_SCHEMA_SHA256 | 0 | 3 (NOT_TESTABLE) | exit 3, branch id "schema SHA-256 mismatch: on-disk pin does not match..." | schema fail-closed digest-mismatch branch (v10 F2: real R3B_SCHEMA/R3B_SCHEMA_SHA256) |
| C17 | R3B_SCHEMA points at a missing file | 0 | 3 (NOT_TESTABLE) | exit 3, branch id "schema pin file missing or unreadable" | schema fail-closed file-missing branch |
| C18 | R3B_SCHEMA_SHA256 is not 64 hex (contains `G`) | 0 | 3 (NOT_TESTABLE) | exit 3, branch id "pinned digest contains non-hex chars" | schema fail-closed malformed-digest branch |
| C19 | REAL r3b_test.sh (T2) via injectable R3B_BP=bp_stub.sh, R3B_CLS=committed classifier; C19a original injection present, C19b absent | C19a 0 / C19b 3 | C19a gate armed + T2 unset transform + BP stub invoked with empty AK/SK (fail-closed stub→401→classifier PASS); C19b gate NOT_TESTABLE + stub NOT invoked | v10 F1: C19 runs the committed r3b_test.sh, NOT a copied gate; assert exact exit codes and stub-invocation markers (ak_present=no / sk_present=no) |

C6, C13, C14, C15-C19 REQUIRE execution against real fixtures (they prove a
code path / fail-closed branch, not a documented expectation).

EXECUTION RECORD (offline functional GO, 2026-11-14):
- Command: `PY=python3 sh scripts/r3b/r3b_fixture_runner.sh --all`
- Result: 20/20 sub-cases PASS (harness_rc=0); every expected exit matched and
  the recorded branch id is the INTENDED branch:
  C1/C4 PASS:T1 (exact principal+account, status 200); C2/C3 FAIL (account/
  principal mismatch, raw value redacted [redacted-field]); C5 require_field;
  C6 duplicate-key; C7 malformed; C8 non-object; C9 PASS:T2 auth-rejection;
  C10 AccessDenied=authz; C11 local/network (detected before structural
  validation — v10 F4); C12 non-allowlist error code (unattributable); C13
  missing request_id; C14 canary_leaks=0 (no canary on stdout/stderr); C15
  sha256sum-absent; C16 digest mismatch; C17 file missing; C18 malformed digest;
  C19a real r3b_test.sh T2 gate armed + BP stub invoked with empty AK/SK
  (fail-closed stub->401->PASS); C19b absent injection exit 3 + stub NOT invoked.
- JSON result records (case, expected/actual exit, branch id, canary_leaks,
  captured stdout+stderr) are in scripts/r3b/results/ (git-ignored, regenerated
  on each run). This record is not committed output; re-run to regenerate.

This proves the classifier and the real r3b_test.sh presence/transform path
behave as designed for the offline matrix. It does NOT prove real BytePlus
identity or credential-source isolation — those require a separate STS GO and
are NOT authorized by this matrix.

Evidence schema (two classes, never merged)
-----------------------------------------------------------------------
- Local isolation: test_case_id, timestamp (UTC), pinned_binary_sha256, build
  commit, schema-pin hash, env snapshot (which BYTEPLUS_/AWS_CONTAINER_* were set
  vs unset, masked), test-case transform applied (T2/T3/T4/T5), alternative
  provisioned + schema-validated + evidence path (T4/T5), capture dir perms,
  rc, classifier exit, value-free per-variable non-empty booleans.
- Remote identity (T1): test_case_id, timestamp, byteplus_account_id (must equal
  EXPECTED_ACCOUNT_ID), PRINCIPAL, RequestID, HTTP status / error code.
- NEVER recorded: raw response, complete JSON line, AK, SK, Authorization header,
  BWS token, full env values, OIDC token file content, CLI profile secrets.

-----------------------------------------------------------------------
Failure policy (binding)
-----------------------------------------------------------------------
- Identity mismatch, credential-source ambiguity / INCONCLUSIVE, ambiguous or
  unattributable result ⇒ R3b = FAIL. Old key is NOT revoked on failure.
- R3b PASS requires: T1 PASS (exact identity+account) AND T2/T3 PASS
  (attributable authentication fail-closed). T4/T5 and T6 are separate work
  packages; NOT TESTABLE is recorded as such and NEVER upgraded to PASS; they do
  not make the identity result cleaner than it is.
- On any PASS, old-key revocation is STILL a separate authorized action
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