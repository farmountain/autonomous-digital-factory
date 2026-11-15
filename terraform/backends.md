# Terraform state isolation — B-EXT-1 dual-root / dual-state layout

As of the frozen ownership-boundary contract (331f4d6), ADF B-EXT-1 uses TWO
Independent Terraform roots, each with its OWN state:

  terraform/iam-bootstrap/   -> state: adf-iam-state
      (owns the 9 iam_* identity/policy/attachment resources)
  terraform/infrastructure/  -> state: adf-tf-state
      (owns vpc/subnet/sg/sg-rule/tos buckets+encryption/ecs/images; no IAM)

This removes the single-root shared-state coupling that would otherwise let an
op_deploy plan/refresh touch IAM resources it has no iam:* permission for
(ownership-boundary contract Sec 0a FUTURE risk).

Common rules (per-backend, enforced by ci/validation):
- R6.1  each root's state bucket name != any evidence bucket name
        (adf-raw-evidence, adf-witness-events, adf-sealed-results,
         adf-audit-logs, adf-recovery).
- R6.2  backend is NOT empty/null in real (non-plan) usage; plan/offline mode
        uses a throwaway local backend only for static validation.
- R6.3  each state bucket is versioned + encrypted, access-controlled separately
        from the evidence-plane IAM.
- AC-7  the two states are mutually isolated (no shared master key / no shared
        full-authority recovery identity; recovery is independent per root).
- AC-8  Root A executable only by adf-bootstrap-admin; Root B only by op_deploy;
        Root B fails closed unless bootstrap_complete=true + schema version 1; the
        A->B interface is identity NAMES only (0600 + checksum + provenance).

Backend is chosen at provisioning time (kept out of committed code per the
no-secret / config discipline); the two state bucket names above are the
intended identities. See the contract evidence
docs/evidence/week6/s13/b-ext1-terraform-ownership-boundary.md.
