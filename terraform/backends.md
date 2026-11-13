# Terraform state isolation design — B-EXT-1
#
# The ADF evidence buckets (adf-raw-evidence, adf-witness-events,
# adf-sealed-results, adf-audit-logs, adf-recovery) are SEALED EVIDENCE. The
# Terraform state file must never be stored in, or managed from, those evidence
# buckets. A separate tf_state bucket holds the plan/state so that:
#   - auditing Terraform state does not touch (or grant access to) sealed evidence,
#   - a state compromise cannot be used to rewrite witness/evidence history,
#   - evidence WORM retains only evidence, never IaC bookkeeping.
#
# Backend is chosen at provisioning time (kept out of committed code per the
# no-secret / config discipline). It is a BytePlus- or other-S3 backend
# (byteplus TOS is S3-compatible) in a SEPARATE bucket, versioned + encrypted.
#
# Requirements that the plan-validation suite enforces (ci/validation):
#   R6.1  tf_state bucket name != any evidence bucket name.
#   R6.2  backend is NOT empty/null in real (non-plan) usage; plan mode uses a
#         throwaway local backend only for static validation.
#   R6.3  state bucket is versioned + encrypted, with access control separate
#         from the evidence-plane IAM.
