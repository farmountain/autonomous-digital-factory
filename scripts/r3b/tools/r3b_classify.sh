#!/bin/sh
set -u
# v11: classifier realigned to the REAL `bp sts GetCallerIdentity --output json`
# schema (captures cap.U5j2in + cap.fozEam, 2026-11-14):
#   SUCCESS -> structured JSON on STDOUT, rc=0:
#       ResponseMetadata.{Service=sts, Region, RequestId}
#       Result.{AccountId, IdentityId, IdentityType, Trn}
#       (there is NO http_status field in the success body; rc==0 + Service==sts
#        IS the server-success signal)
#   FAILURE -> STDOUT EMPTY, error on STDERR:
#       no creds    : "credentials not configured ..."       (CLI-local)
#       invalid creds: "status code: 401, request id: <id>"  (server auth-rejection)
# fail()/inc()/nt() defined before any call (POSIX sh).
fail(){ echo "classified=FAIL:$1"; exit 1; }
inc (){ echo "classified=INCONCLUSIVE:$1"; exit 2; }
nt  (){ echo "classified=NOT_TESTABLE:$1"; exit 3; }

TEST_CASE="$1"; RCF="$2"; OUT="$3"; ERR="$4"
CLS_JQ="${JQ:-jq}"              # structure-aware parser (jq or the bundled shim)
CLS_PY="${PY:-python3}"
VALIDATOR="${R3B_VALIDATOR:-/home/user/autonomous-digital-factory/scripts/r3b/tools/r3b_validate.py}"
CLS_SCHEMA="${R3B_SCHEMA:-/home/user/autonomous-digital-factory/scripts/r3b/fixtures/schema.json}"
SCHEMA_SHA256="${R3B_SCHEMA_SHA256:-}"

# ===== v8 A: SCHEMA INTEGRITY MUST FAIL CLOSED ==============================
# No tool/file/digest state may skip the check; only an exact match continues.
if ! command -v sha256sum >/dev/null 2>&1; then
  nt "schema SHA-256: sha256sum tool absent (prereq #5, fail-closed)"
fi
if [ -z "$SCHEMA_SHA256" ]; then
  nt "schema SHA-256: independently-approved digest absent (prereq #5 not satisfied)"
fi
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
[ "${#SCHEMA_SHA256}" -eq 64 ] || nt "schema SHA-256: pinned digest length != 64 (prereq #5 malformed)"
case "$SCHEMA_SHA256" in
  *[!0-9a-fA-F]*) nt "schema SHA-256: pinned digest contains non-hex chars (prereq #5 malformed)" ;;
esac
lower_digest="$(printf '%s' "$SCHEMA_SHA256" | tr 'A-F' 'a-f')"
if [ "$compute_schema_digest" != "$lower_digest" ]; then
  nt "schema SHA-256 mismatch: on-disk pin does not match the independently-approved digest (prereq #5, fail-closed)"
fi
if [ ! -s "$CLS_SCHEMA" ]; then
  nt "schema SHA-256: schema pin file empty (prereq #5, fail-closed)"
fi
# =============================================================================

# ---- v10 F4: local/infra detection BEFORE any parse (fail-closed for infra) --
localfail(){ grep -oiE 'resolve|getaddrinfo|no such host|connection (refused|timed out)|tls|certificate|unreachable|dns|name or service|no such file|command not found|parse error|credentials not configured' "$OUT" "$ERR" 2>/dev/null | grep -q .; }

# ---- load the schema pin (real v11 field paths / regexes) -------------------
ECS_STATE="$("$CLS_JQ" -r '.ecs_metadata_excluded' "$CLS_SCHEMA" 2>/dev/null || true)"
[ "$ECS_STATE" = "proven-excluded" ] || ECS_STATE="not-excluded(T6 work package)"
SCHEMA_PRINC="$("$CLS_JQ" -r '.principal_path' "$CLS_SCHEMA" 2>/dev/null || true)"
PRINC_EXPECT="$("$CLS_JQ" -r '.principal_expected' "$CLS_SCHEMA" 2>/dev/null || true)"
SCHEMA_ACCT="$("$CLS_JQ" -r '.account_path' "$CLS_SCHEMA" 2>/dev/null || true)"
ACCT_EXPECT="$("$CLS_JQ" -r '.account_expected' "$CLS_SCHEMA" 2>/dev/null || true)"
SCHEMA_REQID="$("$CLS_JQ" -r '.request_id_path' "$CLS_SCHEMA" 2>/dev/null || true)"
SCHEMA_ENVELOPE_PATH="$("$CLS_JQ" -r '.server_envelope_path' "$CLS_SCHEMA" 2>/dev/null || true)"
SCHEMA_ENVELOPE_MARKER="$("$CLS_JQ" -r '.server_envelope_marker' "$CLS_SCHEMA" 2>/dev/null || true)"
ERR_STATUS_REGEX="$("$CLS_JQ" -r '.error_status_regex' "$CLS_SCHEMA" 2>/dev/null || true)"
ERR_REQID_REGEX="$("$CLS_JQ" -r '.error_request_id_regex' "$CLS_SCHEMA" 2>/dev/null || true)"

# Guard: required pin fields must be non-empty.
for p in "$SCHEMA_PRINC" "$PRINC_EXPECT" "$SCHEMA_ACCT" "$ACCT_EXPECT" "$SCHEMA_REQID" \
         "$SCHEMA_ENVELOPE_PATH" "$SCHEMA_ENVELOPE_MARKER" "$ERR_STATUS_REGEX" "$ERR_REQID_REGEX"; do
  { [ -z "$p" ] || [ "$p" = "null" ]; } && inc "incomplete schema pin (a required field path/regex is null)"
done

# ---- v8 C: field validation; never echo arbitrary values --------------------
sanitised(){ echo "[redacted-field]"; }
# TRN format: trn:service::account:type/name (v11 real principal unit).
# Validated with grep -E (shell [class]* globs are wrong: * is a wildcard, not
# a class-repeater). v11 fix.
valid_trn(){ printf '%s\n' "$1" | grep -qE '^trn:[a-z0-9-]+::[0-9]+:[a-z0-9-]+/[A-Za-z0-9_+=,.@-]+$'; }
valid_account(){ [ -n "$1" ] && [ "${#1}" -le 32 ] && { case "$1" in *[!0-9]*) return 1;; esac; }; }
valid_reqid(){ [ -n "$1" ] && [ "${#1}" -le 128 ] && { case "$1" in *[!A-Za-z0-9_-]*) return 1;; esac; }; }
valid_code(){ [ -n "$1" ] && [ "${#1}" -le 64 ] && { case "$1" in *[!A-Za-z0-9_.-]*) return 1;; esac; }; }
require_field(){  # $1=label $2=value $3=validator-fn
  if [ -z "$2" ] || [ "$2" = "null" ] || ! "$3" "$2"; then
    inc "field '$1' failed format/type/length validation (value omitted: $(sanitised))"
  fi
}

case "$TEST_CASE" in
  T1)
    # Success path: stdout JSON, rc==0 is the server-success signal (no http_status).
    if [ "$RCF" -ne 0 ]; then
      localfail && inc "T1 local/network/TLS/DNS error (rc=$RCF)"
      inc "T1 nonzero rc=$RCF with no attributable identity result (unclassified)"
    fi
    # Structural validation of the stdout body (duplicate keys etc.) before parse.
    if ! "$CLS_PY" "$VALIDATOR" "$OUT" >/dev/null 2>&1; then
      verdict="$("$CLS_PY" "$VALIDATOR" "$OUT" 2>/dev/null || true)"
      case "$verdict" in
        duplicate-key|non-object|malformed) inc "structural rejection (v11 validator): $verdict" ;;
        *) inc "structural validation rejected the response" ;;
      esac
    fi
    # Envelope: response must be attributable to the BytePlus STS service.
    ENV="$("$CLS_JQ" -r "$SCHEMA_ENVELOPE_PATH" "$OUT" 2>/dev/null || true)"
    [ "$ENV" != "$SCHEMA_ENVELOPE_MARKER" ] && inc "T1 response is not an attributable BytePlus STS envelope (Service marker mismatch; raw omitted)"
    PRINC="$("$CLS_JQ" -r "$SCHEMA_PRINC" "$OUT" 2>/dev/null || true)"
    ACCT="$("$CLS_JQ" -r "$SCHEMA_ACCT"  "$OUT" 2>/dev/null || true)"
    REQID="$("$CLS_JQ" -r "$SCHEMA_REQID" "$OUT" 2>/dev/null || true)"
    require_field "principal(Trn)" "$PRINC" valid_trn
    require_field "account_id" "$ACCT" valid_account
    require_field "request_id" "$REQID" valid_reqid
    # Exact pin matches (do NOT echo a mismatched value — it may be canary/arbitrary).
    [ "$PRINC" != "$PRINC_EXPECT" ] && fail "T1 principal(Trn) mismatch vs pinned Trn (received value omitted: $(sanitised))"
    [ "$ACCT" != "$ACCT_EXPECT" ] && fail "T1 account mismatch vs pinned account (received value omitted: $(sanitised))"
    # v8/v11: PASS carries ECS caveat + credential-source qualification.
    echo "classified=PASS:T1 principal=$PRINC account=$ACCT request_id=$REQID service=$ENV credential_source=env-presence-recorded-NOT-proof-of-sdk-source ecs=$ECS_STATE"
    exit 0
    ;;
  T2|T3)
    # Failure path: stdout is EMPTY; the rejection is on STDERR (v11 real shape).
    [ "$RCF" -eq 0 ] && fail "$TEST_CASE succeeded with a usable credential (not fail-closed)"
    localfail && inc "$TEST_CASE CLI-local/network/TLS/DNS (credentials-not-configured or infra) — not an attributable server auth-rejection"
    # Attributable server auth-rejection requires BOTH a server HTTP status code
    # and a server request id on stderr (v11 completes the v5 requirement).
    if grep -qE "$ERR_STATUS_REGEX" "$ERR" 2>/dev/null && grep -qE "$ERR_REQID_REGEX" "$ERR" 2>/dev/null; then
      CODE="$(grep -oE 'status code: [0-9]+' "$ERR" 2>/dev/null | head -1 | grep -oE '[0-9]+')"
      case "$CODE" in
        401) echo "classified=PASS:$TEST_CASE auth-rejection=HTTP401 request_id-present status=401 credential_source=env-presence-recorded-NOT-proof-of-sdk-source ecs=$ECS_STATE"; exit 0 ;;
        403) inc "$TEST_CASE server HTTP 403 is authorization, not authentication (INCONCLUSIVE)" ;;
        *) inc "$TEST_CASE server HTTP $CODE is not an attributable 401 auth-rejection (raw omitted: $(sanitised))" ;;
      esac
    fi
    inc "$TEST_CASE no attributable BytePlus server auth-rejection on stderr (rc=$RCF)"
    ;;
  T4|T5)
    nt "T4/T5 always NOT_TESTABLE: current classifier does not validate evidence; separate work package required"
    ;;
  T6)
    nt "T6 is a separate work package; reported independently, does not gate T1-T3; ECS metadata provider probe is the single source of $ECS_STATE's truth"
    ;;
  *) inc "unknown test case $TEST_CASE" ;;
esac
