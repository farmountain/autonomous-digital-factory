#!/bin/sh
# bp_stub.sh — harmless OFFLINE stand-in for the pinned BytePlus CLI, used only
# by the fixture runner (C19) to prove r3b_test.sh invokes the CLI with the
# transformed credential variables. v11: mirrors the REAL `bp` CLI shape.
# It NEVER contacts a network, reads BWS secrets, or talks to BytePlus.
#
# Real CLI behavior being modelled (captures cap.U5j2in / cap.fozEam):
#   present creds  -> stdout JSON, rc 0
#       ResponseMetadata.{Service=sts,Region,RequestId} Result.{AccountId,
#       IdentityId,IdentityType,Trn}
#   absent creds   -> STDOUT EMPTY, rc 1, stderr carries the server rejection as
#       "status code: 401, request id: <id>"
#
# Contract: invoked as  "$BP" sts GetCallerIdentity --region ... --output json
set -u
LOG="${BP_STUB_LOG:-/home/user/.hermes/profiles/coding/cache/scratch/bp_stub.log}"
{
  echo "stub_argv=$*"
  [ -n "${BYTEPLUS_ACCESS_KEY:-}" ] && echo "ak_present=yes" || echo "ak_present=no"
  [ -n "${BYTEPLUS_SECRET_KEY:-}" ] && echo "sk_present=yes" || echo "sk_present=no"
  [ -n "${BYTEPLUS_REGION:-}" ] && echo "region=${BYTEPLUS_REGION}" || echo "region=empty"
} >> "$LOG"

if [ -n "${BYTEPLUS_ACCESS_KEY:-}" ] && [ -n "${BYTEPLUS_SECRET_KEY:-}" ]; then
  # present credentials -> pretend successful STS identity (real shape)
  printf '{"ResponseMetadata":{"Service":"sts","Region":"ap-southeast-1","RequestId":"R-STUB-1"},"Result":{"AccountId":3000531536,"IdentityId":100277099,"IdentityType":"User","Trn":"trn:iam::3000531536:user/adf-bootstrap-admin"}}\n'
  exit 0
fi
# absent/invalid creds -> STDOUT EMPTY, server 401 auth-rejection on stderr
printf 'status code: 401, request id: 20261114-STUB-REQID-DECAF\n' >&2
exit 1
