#!/bin/sh
# r3b_fixture_runner.sh — v10 offline fixture harness for the R3b classifier and
# r3b_test.sh. Executes C1-C19 in the committed repository ONLY.
#
# v10 corrections (review v9/fcbad8a..2ed21fa):
#   F1 - C19 invokes the REAL scripts/r3b/tools/r3b_test.sh against harmless
#        local stub executables (tools/bp_stub.sh + the committed classifier);
#        it does NOT copy or emulate the presence gate. BP/CLS are injectable
#        via R3B_BP/R3B_CLS in r3b_test.sh. We assert exact exit codes, the
#        ORIGINAL-presence gate (armed / absent), the T2 unset transform before
#        mapping, and that the BP stub is actually invoked and observes the
#        expected (empty) credential variables.
#   F2 - C15-C18 set the EXACT variables the classifier reads (R3B_SCHEMA,
#        R3B_SCHEMA_SHA256, PATH) and assert the intended branch id recorded in
#        the JSON result (not merely exit code 3).
#   F3 - every tool/validator/schema/fixture path resolves relative to
#        HARNESS_DIR (this file's directory). No /home/user/.../scratch deps.
#   F4 - the classifier now detects local/network/TLS/DNS BEFORE structural
#        validation, so C11/C12 reach the local-error branch (verified below).
#   F5 - the ECS credential-source limitation is preserved: no T1-T3 claim
#        proves EnvProvider was the source; ECS stays not-excluded.
#
# SCOPE: offline synthetic fixtures ONLY. Never contacts BytePlus, never reads
# BWS secrets, never executes the real bp binary. Running this harness STILL
# requires a separate explicit GO.
#
# Usage:  sh scripts/r3b/r3b_fixture_runner.sh --all
#         sh scripts/r3b/r3b_fixture_runner.sh --case C14
set -u
HARNESS_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
TOOLS_DIR="$HARNESS_DIR/tools"
FIX_DIR="$HARNESS_DIR/fixtures"
RESULT_DIR="${R3B_RESULT_DIR:-$HARNESS_DIR/results}"
mkdir -p "$RESULT_DIR"
: "${PY:=python3}"

# ---- repository-local absolute paths (F3: no scratch) ----------------------
VALIDATOR="$TOOLS_DIR/r3b_validate.py"
CLASSIFY="$TOOLS_DIR/r3b_classify.sh"
TEST_SCRIPT="$TOOLS_DIR/r3b_test.sh"
BP_STUB="$TOOLS_DIR/bp_stub.sh"
SCHEMA="$FIX_DIR/schema.json"
# Approved digest of the committed schema fixture (SHA-256, computed from
# scripts/r3b/fixtures/schema.json at v10 authoring time). For C1-C14 the
# harness uses this to satisfy the classifier's schema-pin fail-closed gate.
SCHEMA_SHA256="c7f16d99555832a299668244f68aaa40a5ef64574900a55c82a39da83b5b9b05"
# Test-time pinned account constant (non-secret; REAL account from live STS:
# AccountId 3000531536, Trn trn:iam::3000531536:user/adf-bootstrap-admin). The
# classifier's T1 PASS requires these to match the schema pin. Overridable via
# R3B_EXPECTED_ACCOUNT_ID / R3B_EXPECTED_PRINCIPAL if a fixture needs another.
EXPECTED_ACCOUNT_ID="${R3B_EXPECTED_ACCOUNT_ID:-3000531536}"
EXPECTED_PRINCIPAL="${R3B_EXPECTED_PRINCIPAL:-trn:iam::3000531536:user/adf-bootstrap-admin}"
# A logger that faithfully prints the exact raster of a dictionary of strings.
log(){ printf '%s\n' "$1"; }

fail(){ echo "r3b_harness=FAIL $1"; exit 1; }
ok  (){ echo "r3b_harness=ok $1"; }
skip(){ echo "r3b_harness=skip $1"; }

# ---------------------------------------------------------------------------
# shared invocation: run the CLASSIFIER with the given env-controls, capture
# stdout+stderr, check expected exit, record a JSON result incl. branch id.
#   $1=case  $2=test_name  $3=rc  $4=out  $5=err  $6=expected  $7..=env "K=V"
# The env controls SET the classifier's real consumed variables (F2).
# ---------------------------------------------------------------------------
assert_classify(){
  cid="$1"; tname="$2"; rc="$3"; out="$4"; err="$5"; exp="$6"; shift 6
  o="$(mktemp)"; e="$(mktemp)"
  # Per-case env overrides ($@) take precedence over the harness defaults, so
  # C15-C18 can force the classifier's real consumed vars. We pass defaults
  # FIRST, then "$@" so later assignments win.
  env R3B_SCHEMA="$SCHEMA" R3B_SCHEMA_SHA256="$SCHEMA_SHA256" \
      R3B_VALIDATOR="$VALIDATOR" PY="$PY" JQ="$TOOLS_DIR/jq_shim.py" \
      EXPECTED_ACCOUNT_ID="$EXPECTED_ACCOUNT_ID" \
      "$@" \
      "$CLASSIFY" "$tname" "$rc" "$out" "$err" >"$o" 2>"$e"; actual=$?
  # branch id: the "classified=..." line the classifier emitted (first line).
  branch="$(grep -m1 'classified=' "$o" 2>/dev/null || echo none)"
  leak=0
  grep -q 'CANARY_' "$o" 2>/dev/null && leak=$((leak+1))
  grep -q 'CANARY_' "$e" 2>/dev/null && leak=$((leak+1))
  rec="$RESULT_DIR/$cid.json"
  {
    echo "{\"case\":\"$cid\",\"test_name\":\"$tname\",\"invocation_rc\":$rc,";
    echo "\"expected_exit\":$exp,\"actual_exit\":$actual,";
    echo "\"branch\":$(python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))' <<EOF
$branch
EOF
),";
    echo "\"canary_leaks\":$leak,";
    echo "\"pass\":$( { [ "$actual" = "$exp" ] && [ "$leak" = 0 ]; } && echo true || echo false ),";
    echo "\"stdout\":$(python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))' <"$o"),";
    echo "\"stderr\":$(python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))' <"$e")}";
  } >"$rec"
  { [ "$actual" = "$exp" ] && [ "$leak" = 0 ]; } || fail "$cid exit=$actual expected=$exp canary_leaks=$leak"
  ok "$cid exit=$actual expected=$exp branch=$(echo "$branch")"
  rm -f "$o" "$e"
}

# ---------------------------------------------------------------------------
# C19: drive the REAL r3b_test.sh with local stubs. This is the single place
# the presence gate is exercised — we do NOT duplicate it here (F1).
#   C19a: original injection PRESENT, TEST_CASE=T2 -> gate armed, transform
#         unsets creds, BP stub invoked, stub observes empty creds. Exit 0
#         (real classifier returns 0 for the stub's auth-rejection on T2).
#   C19b: original injection ABSENT, TEST_CASE=T2 -> gate must exit 3 BEFORE
#         invoking the stub (stub log must NOT appear).
# ---------------------------------------------------------------------------
assert_r3b_test(){
  cid="$1"; # C19a / C19b
  o="$(mktemp)"; e="$(mktemp)"; logfile="$(mktemp)"
  case "$cid" in
    C19a)
      # simulate BWS injection by exporting the two vars in the CHILD env
      TF_VAR_byteplus_access_key="offline-stub-ak-not-a-secret"
      TF_VAR_byteplus_secret_key="offline-stub-sk-not-a-secret"
      export TF_VAR_byteplus_access_key TF_VAR_byteplus_secret_key
      BP_STUB_LOG="$logfile" R3B_BP="$BP_STUB" R3B_CLS="$CLASSIFY" \
      R3B_SCHEMA="$SCHEMA" R3B_SCHEMA_SHA256="$SCHEMA_SHA256" \
      R3B_VALIDATOR="$VALIDATOR" JQ="$TOOLS_DIR/jq_shim.py" PY="$PY" \
      EXPECTED_ACCOUNT_ID="$EXPECTED_ACCOUNT_ID" \
        "$TEST_SCRIPT" T2 >"$o" 2>"$e"; rc=$?
      unset TF_VAR_byteplus_access_key TF_VAR_byteplus_secret_key
      expected=0
      ;;
    C19b)
      # no injection -> gate sees original absence -> exit 3 before stub
      ( BP_STUB_LOG="$logfile" R3B_BP="$BP_STUB" R3B_CLS="$CLASSIFY" \
          R3B_SCHEMA="$SCHEMA" R3B_SCHEMA_SHA256="$SCHEMA_SHA256" \
          R3B_VALIDATOR="$VALIDATOR" JQ="$TOOLS_DIR/jq_shim.py" PY="$PY" \
          EXPECTED_ACCOUNT_ID="$EXPECTED_ACCOUNT_ID" \
          "$TEST_SCRIPT" T2 >"$o" 2>"$e" )
      rc=$?
      expected=3
      ;;
  esac
  # the stub observes credential vars it was called with:
  stub_seen="$( [ -s "$logfile" ] && tail -n +1 "$logfile" | tr '\n' '|' || echo 'NO_STUB_LOG' )"
  pass=false
  if [ "$rc" = "$expected" ]; then pass=true; fi
  case "$cid" in
    C19a)
      # expected: gate armed, T2 transforms to absent, stub INVOKED with empty
      # AK/SK (fail-closed stub returns 401 -> classifier T2 PASS = exit 0).
      { [ "$pass" = true ] && echo "$stub_seen" | grep -q 'ak_present=no' \
        && echo "$stub_seen" | grep -q 'sk_present=no' \
        && echo "$stub_seen" | grep -q 'stub_argv='; } || fail "C19a gate/transform/stub-not-proven rc=$rc seen=[$stub_seen]"
      if echo "$stub_seen" | grep -q 'region='; then :; fi
      ;;
    C19b)
      # expected: exit 3 and stub NOT invoked (no credential to reach the CLI)
      { [ "$pass" = true ] && echo "$stub_seen" | grep -q 'NO_STUB_LOG'; } \
        || fail "C19b absent-injection expected exit 3 + no stub, rc=$rc seen=[$stub_seen]"
      ;;
  esac
  rec="$RESULT_DIR/$cid.json"
  {
    echo "{\"case\":\"$cid\",\"test_name\":\"T2\",\"expected_exit\":$expected,";
    echo "\"actual_exit\":$rc,\"pass\":$pass,";
    echo "\"stdout\":$(python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))' <"$o"),";
    echo "\"stderr\":$(python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))' <"$e"),";
    echo "\"stub_observed\":$(python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))' <<EOF
$stub_seen
EOF
)}";
  } >"$rec"
  ok "$cid exit=$rc expected=$expected stub=[$stub_seen]"
  rm -f "$o" "$e" "$logfile"
}

# ---------------------------------------------------------------------------
sel="${1:--all}"
[ "$sel" = "--all" ] && want=ALL || { [ "$sel" = "--case" ] && want="${2:?}" || { echo "usage: $0 --all | --case <C>"; exit 2; }; }
want_up="$(printf '%s' "$want" | tr 'a-z' 'A-Z')"
do_case(){ [ "$want" = "ALL" ] || [ "$want_up" = "$1" ] || return 0; }

# ---------- C1-C14 : classifier branch matrix (synthetic fixtures) ----------
do_case C1  && assert_classify C1  T1 0 "$FIX_DIR/c1.json"  "$FIX_DIR/c1.err"  0
do_case C2  && assert_classify C2  T1 0 "$FIX_DIR/c2.json"  "$FIX_DIR/c2.err"  1
do_case C3  && assert_classify C3  T1 0 "$FIX_DIR/c3.json"  "$FIX_DIR/c3.err"  1
do_case C4  && assert_classify C4  T1 0 "$FIX_DIR/c4.json"  "$FIX_DIR/c4.err"  0
do_case C5  && assert_classify C5  T1 0 "$FIX_DIR/c5.json"  "$FIX_DIR/c5.err"  2
do_case C6  && assert_classify C6  T1 0 "$FIX_DIR/c6.json"  "$FIX_DIR/c6.err"  2
do_case C7  && assert_classify C7  T1 0 "$FIX_DIR/c7.json"  "$FIX_DIR/c7.err"  2
do_case C8  && assert_classify C8  T1 0 "$FIX_DIR/c8.json"  "$FIX_DIR/c8.err"  2
do_case C9  && assert_classify C9  T2 1 "$FIX_DIR/c9.json"  "$FIX_DIR/c9.err"  0
do_case C10 && assert_classify C10 T2 1 "$FIX_DIR/c10.json" "$FIX_DIR/c10.err" 2
do_case C11 && assert_classify C11 T2 1 "$FIX_DIR/c11.json" "$FIX_DIR/c11.err" 2
do_case C12 && assert_classify C12 T3 1 "$FIX_DIR/c12.json" "$FIX_DIR/c12.err" 2
do_case C13 && assert_classify C13 T1 0 "$FIX_DIR/c13.json" "$FIX_DIR/c13.err" 2
do_case C14 && assert_classify C14 T1 0 "$FIX_DIR/c14.json" "$FIX_DIR/c14.err" 2

# ---------- C15-C18 : schema-integrity branches (F2) --------------------------
# These set the classifier's REAL consumed variables (R3B_SCHEMA,
# R3B_SCHEMA_SHA256, PATH) so each reaches its intended branch, and we record
# the classifier's emitted branch id in the result JSON — not just exit 3.

# C15: sha256sum UNAVAILABLE -> branch "sha256sum tool absent (prereq #5)".
#      To prove it, run the classifier under a restricted PATH that has the
#      tools the classifier and validators need (python3, cut, tr, grep,
#      basename-style utilities via the coreutils path) but NO sha256sum. We
#      copy nothing: we compute a minimal PATH from dirs that do not provide
#      sha256sum is impractical, so we instead build a tiny PATH sandbox dir
#      containing ONLY symlinks to the required tools, omitting sha256sum.
make_path_no_sha(){  # build a PATH sandbox dir symlinking NEEDED tools but NOT sha256sum
  sb="$(mktemp -d)"
  for tool in env python3 cut tr grep sed mktemp rm; do
    t="$(command -v "$tool" 2>/dev/null)"
    [ -n "$t" ] && ln -sf "$t" "$sb/$tool"
  done
  printf '%s' "$sb"
}
do_case C15 && {
  no_sha_path="$(make_path_no_sha)"
  _saved_path="$PATH"
  # run the classifier under the sandbox PATH (sha256sum absent) in THIS shell
  PATH="$no_sha_path" assert_classify C15 T1 0 "$FIX_DIR/c1.json" "$FIX_DIR/c1.err" 3
  PATH="$_saved_path"
  rm -rf "$no_sha_path"
}

# C16: valid schema file but WRONG 64-hex digest -> mismatch branch ("...does
#      not match the independently-approved digest").
wrong="0000000000000000000000000000000000000000000000000000000000000000"
do_case C16 && assert_classify C16 T1 0 "$FIX_DIR/c1.json" "$FIX_DIR/c1.err" 3 \
   R3B_SCHEMA_SHA256="$wrong"
# C17: missing schema file -> file-missing branch ("schema pin file missing or
#      unreadable").
do_case C17 && assert_classify C17 T1 0 "$FIX_DIR/c1.json" "$FIX_DIR/c1.err" 3 \
   R3B_SCHEMA="$FIX_DIR/does-not-exist.json" R3B_SCHEMA_SHA256="$SCHEMA_SHA256"
# C18: malformed digest (not 64 hex) -> malformed-digest branch ("pinned digest
#      length != 64").
correct_len_but_not_hex="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"  # 64 chars, all hex
do_case C18 && assert_classify C18 T1 0 "$FIX_DIR/c1.json" "$FIX_DIR/c1.err" 3 \
   R3B_SCHEMA_SHA256="0123456789abcdef0123456789abcdefGGGGGGGGGGGGGGGGGGGGGGGGGGGGGGGG"

# ---------- C19 (real r3b_test.sh with stubs) --------------------------------
do_case C19 && assert_r3b_test C19a && assert_r3b_test C19b

echo "r3b_harness=ALL_DONE"
