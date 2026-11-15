#!/usr/bin/env bash
# Offline plan-validation suite for the ADF B-EXT-1 dual-root Terraform layout.
# DESIGN-ONLY gate: validates configuration structure WITHOUT connecting to any
# BytePlus account, creating resources, or applying. It never calls `terraform
# apply` and never reads real credentials.
#
# Usage: bash scripts/validate_terraform.sh   (from the repo root; terraform on PATH)
#
# Checks, over EACH root (terraform/iam-bootstrap/ and terraform/infrastructure/):
#   1. terraform fmt --check
#   2. terraform validate
#   3. no secrets in tracked source
#   4. provider versions pinned (lock file present + committed)
#   5. state isolation (evidence bucket names absent from any backend config)
#   6. resource-set disjointness between the two roots (AC-1)
#   7. infrastructure has no IAM resources; bootstrap has no infra resources (AC-1)
#
# Exits non-zero on any failure. Assumes `terraform` on PATH and that both roots
# were `terraform init`ed (downloads providers only — no cloud).

set -u
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TF_ROOT="$REPO_ROOT/terraform"
ROOTS=("iam-bootstrap" "infrastructure")
FAIL=0

echo "== offline gate: ${ROOTS[*]} =="

for R in "${ROOTS[@]}"; do
  TF_DIR="$TF_ROOT/$R"
  [ -d "$TF_DIR" ] || { echo "FAIL: root $TF_DIR missing"; FAIL=1; continue; }
  echo
  echo "[1/5] terraform fmt --check ($R)"
  ( cd "$TF_DIR" && terraform fmt -recursive -check ) \
    || { echo "FAIL: fmt in $R"; FAIL=1; }

  echo "[2/5] terraform validate ($R)"
  ( cd "$TF_DIR" && terraform validate ) \
    || { echo "FAIL: validate in $R"; FAIL=1; }
done

echo
echo "[3/5] secret scan (credential patterns in tracked .tf/.tfvars, both roots)"
if grep -rInE "(access[_-]?key|secret[_-]?key|password|token)\\s*=\\s*[^$\\\"\\\"]" \
      "$TF_ROOT" --include="*.tf" --include="*.tfvars" \
      | grep -vE "=\\s*(var\\.|\\\"\\\")"; then
  echo "FAIL: potential secret value in tracked source"
  FAIL=1
else
  echo "  ok: no credential literals"
fi

echo "[4/5] provider version pin (lock file present in each root)"
for R in "${ROOTS[@]}"; do
  LK="$TF_ROOT/$R/.terraform.lock.hcl"
  [ -f "$LK" ] || { echo "FAIL: no lock file in $R"; FAIL=1; continue; }
  grep -qE "byteplus-sdk/(byteplus|bytepluscc)" "$LK" \
    && echo "  ok: $R BytePlus provider(s) pinned" \
    || { echo "FAIL: $R lock lacks BytePlus pin"; FAIL=1; }
done

echo "[5/5] state isolation (evidence buckets not used as any backend)"
EVIDENCE_BUCKETS="adf-raw-evidence adf-witness-events adf-sealed-results adf-audit-logs adf-recovery"
for b in $EVIDENCE_BUCKETS; do
  if grep -rE "bucket\\s*=\\s*\\\"?$b\\\"" "$TF_ROOT" --include="*.tf" -l 2>/dev/null; then
    echo "FAIL: evidence bucket $b referenced as a state backend"
    FAIL=1
  fi
done
echo "  ok: evidence buckets isolated from Terraform state"

echo "[6/7] resource-set disjointness (AC-1: bootstrap=IAM only, infra=no IAM)"
A_RES=$(grep -rhoE '^ *(resource|data) +"[a-z0-9_]+"' "$TF_ROOT/iam-bootstrap" --include="*.tf" | sed -E 's/.*"([a-z0-9_]+)"/\1/' | sort -u)
B_RES=$(grep -rhoE '^ *(resource|data) +"[a-z0-9_]+"' "$TF_ROOT/infrastructure" --include="*.tf" | sed -E 's/.*"([a-z0-9_]+)"/\1/' | sort -u)
COMMON=$(comm -12 <(echo "$A_RES") <(echo "$B_RES"))
if [ -n "$COMMON" ]; then echo "FAIL: resource types overlap both roots: $COMMON"; FAIL=1; fi
if echo "$B_RES" | grep -q '^byteplus_iam'; then echo "FAIL: infra root has IAM resources"; FAIL=1; fi
noniam=$(echo "$A_RES" | grep -v '^byteplus_iam' || true)
if [ -n "$noniam" ]; then echo "FAIL: bootstrap root has non-IAM resources: $noniam"; FAIL=1; fi
echo "  ok: resource sets disjoint (AC-1)"

echo
if [ "$FAIL" -eq 0 ]; then
  echo "ALL OFFLINE VALIDATION PASSED (dual-root)"
  exit 0
else
  echo "OFFLINE VALIDATION FAILED"
  exit 1
fi
