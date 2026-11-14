# B-EXT-1 Readiness Status Update — offline schema/validation verification (2026-11-14)

Scope: GO was limited to offline verification + documentation. NO terraform
plan, NO apply, NO cloud resource creation, NO credentials, NO spend. Terraform
plan remains a separately-authorized action; apply/provisioning NOT authorized.

## What this update records

Closes the previously-flagged "network.tf / compute.tf parameter names
unverified against provider schema" gap with real offline evidence, and marks
the provision CV auth-package (phase-b-ext-bext1-auth-package.md) as READY
(go/no-go contract in place, awaiting an explicit provisioning GO).

## Evidence (all offline, reproducible)

1. Provider schema presence — every resource type the terraform profile uses is
   present in the live `byteplus` provider schema (`terraform providers schema
   -json`):
     byteplus_vpc, byteplus_subnet, byteplus_security_group,
     byteplus_security_group_rule, byteplus_tos_bucket, byteplus_ecs_instance
   Present: YES (all six).
   (Unmaintained legacy provider marks no args `required`; validity of the real
   argument names is proven by #2.)

2. `terraform validate` (current working tree `terraform/`) -> "Success! The
   configuration is valid." Clean compile implies every argument name used
   matches the provider schema.

3. NEGATIVE CONTROL (proves the gate is real, not vacuous): adding a bogus
   resource arg `definitely_not_a_real_arg = "zzz"` to a throwaway copy under
   /tmp causes terraform validate to REJECT with
   `An argument named "definitely_not_a_real_arg" is not expected here.`
   => a wrong argument name IS caught; the clean tree therefore genuinely has
   schema-valid names. (`rm -rf /tmp/tfneg` cleaned the throwaway.)

4. Full offline gate `sh scripts/validate_terraform.sh` -> ALL OFFLINE VALIDATION
   PASSED (terraform fmt --check, validate, no-secret scan, provider version pin,
   state/evidence-bucket isolation).

## Auth-package status

phase-b-ext-bext1-auth-package.md is the provisioning go/no-go contract. It
remains a DOCUMENT; it provisions nothing. With schema-validity now confirmed
by the above, the package is READY to be signed by an explicit provisioning GO.
In particular the boundary items it names are unchanged and still mandatory:
A real-service semantics, B real state locking/confidentiality, C SGD 50 as
authorization ceiling (not enforced cap), D real custody separation, plus the
minimality rule (no B-EXT-2..5 resources in B-EXT-1).

## Status

- B-EXT-1 offline readiness: verified complete (this update).
- Terraform plan: NOT executed (separately authorized action).
- Provisioning / apply / spend: NOT authorized.
