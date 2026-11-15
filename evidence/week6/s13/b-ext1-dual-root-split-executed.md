# B-EXT-1 — dual-root / dual-state SPLIT executed (first implementation GO)

2026-11-14. GO (user "go"): first implementation work package = dual-root/
dual-state split per frozen spec 331f4d6, ONLY. Returns: two terraform roots,
independent backend/state config, controlled identity-name handoff, AC-1..8
offline static checks + tests, disjoint resource sets, preserved fail-closed +
delete/retention Deny. NO IAM modification, NO plan/apply, NO cloud/spend.

## What changed (code/terrraform structure only)
Old single root (IAM + infra in one module/state) was split into:

  terraform/iam-bootstrap/   Root A — owns the 9 iam_* resources (users,
                             policies, attachments) + handoff outputs (NAMES).
                             Executor: adf-bootstrap-admin. State: adf-iam-state.
  terraform/infrastructure/  Root B — owns vpc/subnet/sg/sg-rule/tos buckets+
                             encryption/ecs/images (NO IAM resources).
                             Executor: op_deploy. State: adf-tf-state.
                             Consumes Root A NAMES via fail-closed handoff gate.

Shared doc updated: terraform/backends.md (two-state scheme R6.x + AC-7/AC-8),
terraform/README.md (layout).

## Preserved invariants (split did NOT broaden scope)
- op_deploy policy kept BYTE-EQUIVALENT to pre-split (create/start/stop only +
  Deny tos delete/delete-bucket/object-lock). The read/Describe actions a plan
  performs are a SEPARATE authorization step (frozen-spec step 2, provider API/
  IAM Action) — NOT added, because the split GO does not authorize IAM-policy
  modification.
- witness/verifier Deny sets preserved verbatim.
- Infrastructure root has ZERO iam resources; bootstrap root has ZERO infra
  resources (AC-1 disjoint, verified).
- Handoff gate fail-closed: infrastructure root's `check "bootstrap_handoff_gate"`
  aborts unless bootstrap_complete=true AND handoff_schema_version==1 (AC-8).
- Hard ceiling, no cloud, no spend.

## Verification (offline, real runs)
- terraform init: rc=0 BOTH roots (providers from pinned lock; read-only).
- terraform fmt -recursive -check: OK both roots.
- terraform validate: Success both roots.
- scripts/validate_terraform.sh (dual-root): ALL OFFLINE VALIDATION PASSED
  (fmt both, validate both, no secret literals, provider pins in both lockfiles,
  evidence buckets isolated from any backend, AC-1 resource disjointness).
- tests/test_tf_owner_split.py (new, AC-1..AC-8 offline): 15 passed.
- tests/test_cidr_validation.py (path retargeted to infrastructure/variables.tf): 19 passed.
- full pytest: 1119 passed; coverage 97.07% (gate >=90%).
- ruff check + format --check: clean.

## AC evidence (offline)
- AC-1 two roots, disjoint resource sets: PASS (bootstrap=9 iam_*, infra=8
  non-iam; zero overlap; no iam in infra, no non-iam in bootstrap).
- AC-2 op_deploy zero iam:* management: PASS (static).
- AC-3 bootstrap no infra resources/permission: PASS (static) at structure;
  bootstrap executor's own granted perms are account-side, verified elsewhere.
- AC-4 A->B interface = identity NAMES only + fail-closed vars: PASS (static).
- AC-5 failure policy + Deny invariants preserved: PASS (static).
- AC-6 design-only, no plan/apply/spend: PASS (this run).
- AC-7 two distinct state identities documented (adf-iam-state / adf-tf-state):
  PASS at document level; real backend isolation = implementation-stage GO.
- AC-8 independent execution authority + handoff fail-closed: PASS (check block
  verified to fire with default bootstrap_complete=false -> plan aborted).

## Boundaries
- No IAM policy modified, no plan/apply, no cloud resource, no spend.
- Next frozen-spec step: provider API + IAM Action console confirmation (op_deploy
  read/Describe set) — a separate GO.
