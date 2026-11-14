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
