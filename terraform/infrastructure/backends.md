# Root B — Infrastructure state (adf-tf-state)

This root (terraform/infrastructure/) owns ONLY the infra resources
(vpc/subnet/sg/sg-rule/tos-buckets+encryption/ecs/images). It has NO IAM
resources and NO access to root-A state.

State identity: adf-tf-state (a BytePlus-TOS/S3-compatible backend, chosen at
provisioning; versioned + encrypted + locked). See the ownership-boundary
contract (AC-7/AC-8): op_deploy must not read adf-iam-state, state recovery for
the two roots is independent, and no single shared master key or
full-authority recovery identity links the two domains.

Input interface from Root A: identity NAMES + account_id via the
schema-versioned, checksummed handoff bundle; this root FAILS CLOSED unless
bootstrap_complete=true and handoff_schema_version matches (main.tf check
block).
