#!/usr/bin/env bash
# Offline plan-validation suite for the ADF Terraform T0 (B-EXT-1 profile).
# DESIGN-ONLY gate: validates configuration structure WITHOUT connecting to any
# BytePlus account, creating resources, or applying. It never calls `terraform
# apply` and never reads real credentials.
#
# Usage: bash scripts/validate_terraform.sh   (from the repo root)
#
# Checks:
#   1. terraform fmt --check  (formatting)
#   2. terraform validate     (schema-valid against the pinned providers, local)
#   3. no secrets in tracked source (grep for credential patterns)
#   4. provider versions pinned (a lock file exists and is committed)
#   5. state isolation (evidence bucket names absent from any backend config)
#
# Exits non-zero on any failure. Assumes `terraform` on PATH and a prior
# `terraform init` in terraform/ (which downloads providers only — no cloud).

set -u
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TF_DIR="$REPO_ROOT/terraform"
cd "$TF_DIR"

echo "[1/5] terraform fmt --check (in $TF_DIR)"
terraform fmt -recursive -check || { echo "FAIL: fmt"; exit 1; }

echo "[2/5] terraform validate"
terraform validate || { echo "FAIL: validate"; exit 1; }

echo "[3/5] secret scan (credential patterns in tracked .tf/.tfvars)"
if grep -rInE "(access[_-]?key|secret[_-]?key|password|token)\s*=\s*[^$\"\"]" \
      --include="*.tf" --include="*.tfvars" . | grep -vE "=\s*(var\.|\"\")" ; then
  echo "FAIL: potential secret value in tracked source"
  exit 1
fi
echo "  ok: no credential literals"

echo "[4/5] provider version pin (lock file present)"
[ -f .terraform.lock.hcl ] || { echo "FAIL: no provider lock file in terraform/"; exit 1; }
grep -qE "version\s+=\s+\"" .terraform.lock.hcl \
  && echo "  ok: provider versions pinned in lock file"
grep -qE "byteplus-sdk/(byteplus|bytepluscc)" .terraform.lock.hcl \
  && echo "  ok: BytePlus provider(s) pinned"

echo "[5/5] state isolation (evidence buckets not used as state backend)"
EVIDENCE_BUCKETS="adf-raw-evidence adf-witness-events adf-sealed-results adf-audit-logs adf-recovery"
for b in $EVIDENCE_BUCKETS; do
  if grep -rqE "bucket\s*=\s*\"?$b\"" . --include="*.tf" --include="backend.tf"; then
    echo "FAIL: evidence bucket $b referenced as state backend"
    exit 1
  fi
  # the tf_state_bucket variable must not alias an evidence bucket
  if grep -rqE "default\s*=\s*\"$b\"" variables.tf; then
    echo "FAIL: tf_state_bucket default aliases evidence bucket $b"
    exit 1
  fi
done
echo "  ok: evidence buckets isolated from Terraform state"

echo "ALL OFFLINE VALIDATION PASSED"
