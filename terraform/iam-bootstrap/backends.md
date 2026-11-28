# Root A — IAM Bootstrap state (adf-iam-state)

This root (terraform/iam-bootstrap/) owns ONLY the 11 iam_* resources. Its
Terraform state is SEPARATE from the infrastructure root (adf-tf-state).

State identity: adf-iam-state (a BytePlus-TOS/S3-compatible backend, chosen at
provisioning; versioned + encrypted + locked). See the ownership-boundary
contract (AC-7/AC-8): root A state must be independently encrypted/versioned/
locked, bootstrap credentials cannot read root-B state, and recovery does not
depend on a single shared full-authority daily identity.

Output interface to Root B: identity NAMES only, via the schema-versioned,
checksummed, audited handoff bundle (never state contents, credentials, or
policy bodies on the wire).

## Backend policies (who can touch which state bucket)

- Root B state policy `adfb-ext1-rootb-state-backend` is DECLARED HERE in
  Terraform (main.tf, resource `op_deploy_state_backend`) together with its
  attachment to `adf-op-deploy`. It is created in the same Bootstrap Apply that
  creates op_deploy, so it is never an untracked manual IAM change. Scope:
  adf-tf-state only, `infrastructure/*` objects, Delete only on `.tflock`.
- Root A state policy `adfb-ext1-roota-state-backend` (adf-bootstrap-admin,
  adf-iam-state) was created via the IAM API BEFORE any Terraform state existed
  (owner-authorized "GO ROOT A ONLY", 2026-11-16) because bootstrap cannot use
  a backend it cannot yet describe. It is deliberately NOT re-declared here —
  redeclaring would make Bootstrap Apply attempt a duplicate create. Bringing it
  under Terraform requires an explicit `import` block/decision by the owner;
  until then it is documented drift, not silently managed.

No root may hold a policy on the other root's state bucket:
bootstrap has no resource on adf-tf-state, op_deploy has no resource on
adf-iam-state.
