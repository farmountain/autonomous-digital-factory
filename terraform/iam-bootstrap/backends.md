# Root A — IAM Bootstrap state (adf-iam-state)

This root (terraform/iam-bootstrap/) owns ONLY the 9 iam_* resources. Its
Terraform state is SEPARATE from the infrastructure root (adf-tf-state).

State identity: adf-iam-state (a BytePlus-TOS/S3-compatible backend, chosen at
provisioning; versioned + encrypted + locked). See the ownership-boundary
contract (AC-7/AC-8): root A state must be independently encrypted/versioned/
locked, bootstrap credentials cannot read root-B state, and recovery does not
depend on a single shared full-authority daily identity.

Output interface to Root B: identity NAMES only, via the schema-versioned,
checksummed, audited handoff bundle (never state contents, credentials, or
policy bodies on the wire).
