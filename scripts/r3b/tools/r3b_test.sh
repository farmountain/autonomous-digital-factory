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
