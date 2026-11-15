# B-EXT-1 Terraform — dual-root layout

FROZEN baseline: ownership-boundary contract `331f4d6`. Identity isolation is
enforced at Terraform ROOT + STATE ownership level, not just by switching
credentials.

```
terraform/
  iam-bootstrap/      Root A — IAM identities, policies, attachments (9 iam_*)
                      state: adf-iam-state ; executor: adf-bootstrap-admin
                      outputs identity NAMES to Root B via handoff bundle
  infrastructure/     Root B — vpc/subnet/sg/sg-rule/tos buckets+encryption/
                      ecs/images (no IAM resources)
                      state: adf-tf-state ; executor: op_deploy
                      consumes Root A NAMES (fail-closed handoff gate)
  backends.md         two-state isolation design (R6.x + AC-7/AC-8)
  PROVIDER_COVERAGE.md  byteplus provider coverage notes
  COST_RECONCILIATION.md SGD ceiling + cost notes
  ADF-INFRA-CONTRACT.md  infra contract
```

Single-root note: these two roots REPLACE the former single-terraform-root that
held both IAM and infra in one module/state. No apply has ever run, so there is
no legacy state to migrate (Sec 0a of the contract).

Execution discipline: each phase (split-freeze was the split GO, then provider
API/IAM Action confirm, then bootstrap plan/apply, then infra plan/apply) has
its own separate authorization GO. Nothing here authorizes IAM change, plan,
apply, resource creation, or spend.
