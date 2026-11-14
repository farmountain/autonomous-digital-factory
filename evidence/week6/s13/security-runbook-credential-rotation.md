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

### Step 3c — R3b execution plan (REVISED DRAFT v5 — NOT authorized to execute)

Status: REVISED DRAFT v5. No GO for execution. Do NOT run STS until this plan is
approved verbatim by the owner (v5 corrects R1-R6 from review of v4/2ef880d and
binds all parsing to a CLI-schema pin + JSON parser that MUST precede any run).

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
5. Clean shell: no `env`/`printenv`/`set -x`/credential debug.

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

# --- R4 core: token from Hermes adf-provisioning process env; never argv/history.
#     (BWS_ACCESS_TOKEN is already exported in that profile env.)

# --- SECURE capture: per-process private dir (mode 700), files mode 600,
#     fresh mktemp, umask 077, trap cleanup on EVERY exit path.
export HOME="$(mktemp -d /tmp/r3b.XXXXXX)"
chmod 700 "$HOME"
umask 077
BP_OUT="$HOME/bp.out"; BP_ERR="$HOME/bp.err"
trap 'rm -rf "$HOME"' EXIT INT TERM HUP

# --- value-free presence booleans (as R3a).
[ -n "${TF_VAR_byteplus_access_key:-}" ] && echo "ak_injected=yes" || echo "ak_injected=no"
[ -n "${TF_VAR_byteplus_secret_key:-}" ] && echo "sk_injected=yes" || echo "sk_injected=no"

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
PINNED field paths from prereq #1. Exit codes: 0=PASS, 1=FAIL, 2=INCONCLUSIVE,
3=NOT_TESTABLE. A nonzero `bp` never maps to PASS unless an attributable, pinned
AUTH-REJECTION code (prereq #3) is present in the STRUCTURED response.

```sh
#!/bin/sh
set -u
TEST_CASE="$1"; RCF="$2"; OUT="$3"; ERR="$4"
CLS_JQ="${JQ:-jq}"          # reliable structure-aware parser (prereq #4)
# Pinned (non-secret) field paths come from prereq #1; here as shell vars.
SCHEMA_PRINC=".principal"   # REPLACE with the pinned path
SCHEMA_ACCT=".account_id"   # REPLACE with the pinned path
SCHEMA_REQID=".request_id"  # REPLACE with the pinned path
SCHEMA_ERRCODE=".error.code" # REPLACE with the pinned path
# Pinned auth-rejection code set (prereq #3).
AUTH_CODES='SignatureDoesNotMatch|InvalidAccessKeyId?|InvalidSignature|InvalidCredential|MissingAccessKeyId'
fail(){ echo "classified=FAIL:$1"; exit 1; }
inc (){ echo "classified=INCONCLUSIVE:$1"; exit 2; }
nt  (){ echo "classified=NOT_TESTABLE:$1"; exit 3; }

case "$TEST_CASE" in
  T1)
    # R4: nonzero exit with a local/infra signature => INCONCLUSIVE, not FAIL.
    if [ "$RCF" -ne 0 ]; then
      if grep -oiE 'resolve|getaddrinfo|no such host|connection (refused|timed out)|tls|certificate|unreachable|dns|name or service|no such file|command not found' "$OUT" "$ERR" 2>/dev/null | grep -q .; then
        inc "T1 local/network/TLS/DNS error (rc=$RCF)"
      fi
      fail "T1 nonzero rc=$RCF (no attributable local sig)"
    fi
    # Structured parse (R2): extract via jq, exact-match, fail closed.
    PRINC="$("$CLS_JQ" -r "$SCHEMA_PRINC" "$OUT" 2>/dev/null)"
    ACCT="$("$CLS_JQ" -r "$SCHEMA_ACCT"  "$OUT" 2>/dev/null)"
    REQID="$("$CLS_JQ" -r "$SCHEMA_REQID" "$OUT" 2>/dev/null)"
    # Missing / duplicate / malformed / unexpected shape => INCONCLUSIVE.
    if [ -z "$PRINC" ] || [ "$PRINC" = "null" ] || [ -z "$ACCT" ] || [ "$ACCT" = "null" ]; then
      inc "T1 schema mismatch (principal/account field absent or unparseable)"
    fi
    # R1: EXACT principal AND EXACT account match.
    [ "$PRINC" != "adf-bootstrap-admin" ] && fail "T1 principal mismatch (got $PRINC)"
    if [ -n "${EXPECTED_ACCOUNT_ID:-}" ]; then
      [ "$ACCT" != "$EXPECTED_ACCOUNT_ID" ] && fail "T1 account mismatch (got $ACCT != pinned $EXPECTED_ACCOUNT_ID)"
    else
      inc "T1 EXPECTED_ACCOUNT_ID not pinned (prereq #2 missing)"
    fi
    echo "classified=PASS:T1 principal=adf-bootstrap-admin account=$ACCT request_id=$REQID"
    exit 0
    ;;
  T2|T3)
    # R3: T2/T3 green ONLY on an attributable BytePlus AUTH-REJECTION code.
    [ "$RCF" -eq 0 ] && fail "$TEST_CASE succeeded with a usable credential (not fail-closed)"
    ERRCODE="$("$CLS_JQ" -r "$SCHEMA_ERRCODE" "$OUT" 2>/dev/null)"
    if [ -n "$ERRCODE" ] && [ "$ERRCODE" != "null" ]; then
      case "$ERRCODE" in
        SignatureDoesNotMatch|InvalidAccessKey|InvalidAccessKeyId|InvalidSignature|InvalidCredential|MissingAccessKeyId)
          echo "classified=PASS:$TEST_CASE auth-rejection=$ERRCODE"; exit 0 ;;
        AccessDenied) inc "$TEST_CASE AccessDenied is authorization, not authentication (INCONCLUSIVE)" ;;
        *) inc "$TEST_CASE error code $ERRCODE is not an attributable auth rejection" ;;
      esac
    fi
    # local/infra | unattributable => INCONCLUSIVE
    if grep -oiE 'resolve|getaddrinfo|no such host|connection (refused|timed out)|tls|certificate|unreachable|dns|name or service|no such file|command not found|parse error' "$OUT" "$ERR" 2>/dev/null | grep -q .; then
      inc "$TEST_CASE local/network/TLS/DNS/CLI error (not attributable)"
    fi
    inc "$TEST_CASE nonzero rc=$RCF with no attributable BytePlus auth-rejection code"
    ;;
  T4|T5)
    nt "T4/T5 require separately-authorized schema-validated non-admin identity"
    ;;
  T6)
    nt "T6 is a separate work package; reported independently, does not gate T1-T3"
    ;;
  *) inc "unknown test case $TEST_CASE" ;;
esac
```

-----------------------------------------------------------------------
R1 — T1 exact account identity (corrected)
-----------------------------------------------------------------------
- EXPECTED_ACCOUNT_ID pinned as a non-secret, independently confirmed constant.
- T1 PASS requires EXACT principal match AND EXACT account-ID match.
- Missing, duplicate, malformed, null, or unexpected fields => INCONCLUSIVE
  (never PASS). Nonzero bp with a local/infra signature => INCONCLUSIVE; a bare
  nonzero without an attributable local signature => FAIL (identity could not be
  established).

-----------------------------------------------------------------------
R2 — Structured JSON parsing + redaction (corrected)
-----------------------------------------------------------------------
- Parsing uses a reliable JSON parser (jq default) against pinned field paths.
- Only principal, account, request ID, HTTP status and error code are extracted.
- NEVER printed: raw response, the compact/pretty full JSON line, credentials,
  Authorization headers, profile contents.
- Parser must be tested (compact JSON, pretty JSON, missing fields, duplicate
  fields, malformed JSON, unexpected shapes) — each such case => INCONCLUSIVE.

-----------------------------------------------------------------------
R3 — T2/T3 attributable authentication rejection (corrected)
-----------------------------------------------------------------------
- Classification reads the STRUCTURED BytePlus SERVICE error code (via pinned
  path), never an arbitrary string match across stdout/stderr.
- Auth-rejection PASS set (pinned): SignatureDoesNotMatch, InvalidAccessKey,
  InvalidAccessKeyId, InvalidSignature, InvalidCredential, MissingAccessKeyId.
- AccessDenied = authorization denial => INCONCLUSIVE, not an auth PASS.
- Local CLI/config/network/TLS/DNS failures and unattributable nonzero exits =>
  INCONCLUSIVE.

-----------------------------------------------------------------------
R4 — T1 failure classification (corrected)
-----------------------------------------------------------------------
| Outcome | Classification |
|---|---|
| principal == adf-bootstrap-admin AND account == EXPECTED_ACCOUNT_ID | PASS |
| principal != adf-bootstrap-admin | FAIL (identity mismatch) |
| account != EXPECTED_ACCOUNT_ID | FAIL (account mismatch) |
| nonzero bp + local/network/TLS/DNS signature | INCONCLUSIVE |
| schematic ambiguity / missing / malformed / null field | INCONCLUSIVE |
| EXPECTED_ACCOUNT_ID not pinned | NOT TESTABLE (blocked on prereq) |

-----------------------------------------------------------------------
R5 — T4/T5 evidence gate (corrected) — remains NOT TESTABLE now
-----------------------------------------------------------------------
- A non-empty evidence file is NOT sufficient. Evidence must be schema-validated
  JSON produced by the SEPARATELY-AUTHORIZED work package, containing the real
  non-admin identity, the provider used (oidc/cli), and a validation digest bound
  to that identity's own pre-validation, plus provider-usage evidence.
- Until that package exists and its evidence is validated, T4/T5 = NOT TESTABLE
  (exit 3), never PASS, never skipped into green.
- No admin alternative identity; never reads/exposes other credentials.

-----------------------------------------------------------------------
R6 — Provider-source inventory (against pinned CLI/SDK)
-----------------------------------------------------------------------
| Provider | Inputs | Handled | Exclusion status |
|---|---|---|---|
| Env (primary) | BYTEPLUS_ACCESS_KEY, BYTEPLUS_SECRET_KEY, BYTEPLUS_SESSION_TOKEN, BYTEPLUS_REGION | mapped / test-overridden | Yes (T1) / override-unset (T2-T5) |
| OIDC | BYTEPLUS_OIDC_TOKEN_FILE, BYTEPLUS_OIDC_ROLE_TRN, BYTEPLUS_OIDC_ROLE_SESSION_NAME, BYTEPLUS_OIDC_ROLE_POLICY, BYTEPLUS_OIDC_STS_ENDPOINT | unset (enumerated) | Excluded in T-series env |
| CLI config | BYTEPLUS_PROFILE, BYTEPLUS_CLI_PROFILE, BYTEPLUS_CLI_CONFIG_FILE, BYTEPLUS_FILE_PATH, ~/.byteplus/config.json | unset + isolated HOME | Excluded in T-series env |
| ECS role | BYTEPLUS_ECS_ROLE_NAME, ECS IMDS (169.254.169.254), AWS_CONTAINER_CREDENTIALS_* | unset env + IMDS reachability recorded (T6) | NOT excluded — separate T6 work package; never claimed |

Do NOT claim complete credential-source isolation where any provider remains
untested or unexcluded (OIDC/CLI unset is evidential; ECS is a separate,
separately-reported result). T6 stays its own work package.

-----------------------------------------------------------------------
Decision table (every row is an output of r3b_classify.sh)
-----------------------------------------------------------------------
| Test | Env creds after inject | Alternative | Decision rule (classifier) |
|---|---|---|---|
| T1 | valid (unchanged) | none | rc0 + structured principal EXACT adf-bootstrap-admin + account EXACT EXPECTED_ACCOUNT_ID => PASS; identity/account mismatch => FAIL; local/net/schema/blank-field => INCONCLUSIVE |
| T2 | unset in child | none | attributable BytePlus auth-rejection code => PASS; STS success => FAIL; AccessDenied (authz) or local/net/TLS/DNS or unattributable => INCONCLUSIVE |
| T3 | invalid literal pair | none | same as T2 |
| T4 | unset in child | REAL non-admin alt identity (schema-validated evidence) | attributable fallback observed => record+classify; source unidentifiable => INCONCLUSIVE; alt not provisioned/validated => NOT TESTABLE (exit 3) |
| T5 | invalid literal pair | REAL non-admin alt identity | same as T4 |
| T6 | n/a | ECS metadata provider | separate work package; provable => record; else NOT TESTABLE; never gates T1-T3 |

Exit-code contract: 0=PASS, 1=FAIL, 2=INCONCLUSIVE, 3=NOT_TESTABLE.

-----------------------------------------------------------------------
Classifier test matrix (offline, synthetic non-secret cases — run under a review
GO before any live run, no BytePlus contact at this step)
-----------------------------------------------------------------------
| Case | Input | Expected | Reason |
|---|---|---|---|
| C1 | valid T1 JSON, principal=adf-bootstrap-admin, account=EXPECTED | PASS | exact match |
| C2 | valid JSON, account != EXPECTED | FAIL | account mismatch |
| C3 | valid JSON, principal != adf-bootstrap-admin | FAIL | identity mismatch |
| C4 | pretty-printed valid response | PASS | parser handles pretty JSON |
| C5 | missing principal field | INCONCLUSIVE | schema mismatch |
| C6 | duplicate principal field | INCONCLUSIVE | ambiguity |
| C7 | malformed JSON | INCONCLUSIVE | unparseable |
| C8 | non-object top level | INCONCLUSIVE | unexpected shape |
| C9 | T2/T3 structured SignatureDoesNotMatch | PASS | attributable auth rejection |
| C10 | T2/T3 structured AccessDenied | INCONCLUSIVE | authorization, not auth |
| C11 | T2/T3 DNS/TLS error text | INCONCLUSIVE | local, not attributable |
| C12 | unstructured/unattributable nonzero | INCONCLUSIVE | cannot attribute |
| C13 | valid T1, request_id absent | INCONCLUSIVE | missing field |
| C14 | raw credential value present in output (negative redaction test) | FAIL test | redaction must suppress it |

These 14 offline cases are executed with jq against synthetic JSON (non-secret)
to prove the classifier behaves correctly before any live STS call.

-----------------------------------------------------------------------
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
