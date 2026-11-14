#!/bin/sh
# bp_stub.sh — harmless OFFLINE stand-in for the pinned BytePlus CLI, used only
# by the fixture runner (C19) to prove that r3b_test.sh invokes the CLI with the
# transformed credential variables. It NEVER contacts a network, reads BWS
# secrets, or talks to BytePlus. It observes the BYTEPLUS_* environment that
# r3b_test.sh set and:
#   - logs which credential variables it observed (to $BP_STUB_LOG);
#   - writes a fixed synthetic JSON body to stdout and a fixed exit code.
#
# Contract with r3b_test.sh: invoked as
#   "$BP" sts GetCallerIdentity --region ... --output json
# r3b_test.sh redirects stdout/stderr to private files. So this stub MUST write
# the body to stdout and the exit code via `exit`.
set -u
LOG="${BP_STUB_LOG:-/home/user/.hermes/profiles/coding/cache/scratch/bp_stub.log}"
{
  echo "stub_argv=$*"
  [ -n "${BYTEPLUS_ACCESS_KEY:-}" ] && echo "ak_present=yes" || echo "ak_present=no"
  [ -n "${BYTEPLUS_SECRET_KEY:-}" ] && echo "sk_present=yes" || echo "sk_present=no"
  [ -n "${BYTEPLUS_REGION:-}" ] && echo "region=${BYTEPLUS_REGION}" || echo "region=empty"
} >> "$LOG"

# A credless invocation must NOT authenticate (fail-closed at the stub too).
if [ -n "${BYTEPLUS_ACCESS_KEY:-}" ] && [ -n "${BYTEPLUS_SECRET_KEY:-}" ]; then
  # present credentials -> pretend successful STS identity (valid new key)
  printf '{"principal":"adf-bootstrap-admin","account_id":"123456789012","request_id":"R-STUB-1","http_status":200,"server":"byteplus-sts"}\n'
  exit 0
fi
# absent/invalid -> pretend server auth rejection
printf '{"server":"byteplus-sts","http_status":401,"error":{"code":"SignatureDoesNotMatch"}}\n'
exit 1
