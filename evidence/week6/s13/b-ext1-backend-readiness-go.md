# B-EXT-1 — Backend Readiness GO + version decision (owner confirmations)

2026-11-16. Owner answered both pending items ("1. yes, 2. yes"):
1. The two state buckets (adf-iam-state, adf-tf-state, region ap-southeast-1) are
   confirmed in the BytePlus console as: versioning Enabled, server-side
   encryption enabled, private ACL/policy, public access disabled, Object
   Lock/WORM NOT enabled (must not block normal Terraform state updates).
   Break-in: step-1 read-only probe (HeadBucket 404->403 = existence confirmed)
   cannot read config values by design (bootstrap is not a TOS reader); this
   confirmation is the OWNER-console authority for the exact config.
2. GO for the Backend Readiness work package: configure backend, upgrade
   Terraform, init, lock tests, cross-read probes, re-verify 9-plan.
   This is a READINESS GO only — it does NOT authorize Bootstrap Apply, does
   NOT create infra resources, does NOT widen bootstrap's IAM, does NOT grant
   any IAM policy change without a separate event. No spend beyond zero-cost
   reads/tests.

## Terraform version decision (unify >=1.11,<2.0)
Required for native S3 backend locking use_lockfile=true (introduced in
Terraform 1.11). Decision: unify required_version in BOTH roots to
">= 1.11.0, < 2.0.0".

Execution-environment alignment facts (must hold, not just declared):
- local/Hermes executor = the Terraform binary used to init/plan (scratch
  install). Must be a 1.11.x (or newer <2.0) nightly/stable build.
- repo offline gate scripts/validate_terraform.sh runs `terraform` on PATH —
  the same 1.11+ binary must be on PATH for that gate.
- CI (.github/workflows/ci.yml) does NOT install or invoke Terraform (pytest/
  ruff only), so there is no separate CI Terraform version to pin; the
  alignment surface is local-on-PATH + Hermes executor.

Backend reality to be verified empirically (not assumed): Root A runs under
adf-bootstrap-admin (iam:*, no tos:*). Its state backend (adf-iam-state) needs
TOS object access (Get/Put/Delete/lock on that bucket). bootstrap currently has
NO tos access — so init/plan against the live bucket may be denied. If so, that
is a READINESS BLOCKER to report, resolved only by a separate, scoped backend
identity/policy event (never by widening bootstrap to a general TOS manager).

## What Backend Readiness must prove (per owner + AS-4)
1. Both roots configure a real (non-local) s3 backend to their own bucket with
   use_lockfile=true, region, endpoint, distinct state key.
2. terraform init succeeds against the live buckets; independent state key
   binding per root.
3. lockfile semantics proven by REAL concurrency: concurrent lock contention,
   lock-conflict rejection, normal unlock, abnormal-lock recovery. Without
   these, AS-4 stays INCONCLUSIVE (a doc claim is not a pass).
4. state custody isolation: Root A cannot read Root B state and vice versa
   (negative cross-read probes must FAIL closed).
5. bootstrap cannot read root-B state; op_deploy cannot read root-A state.
6. Re-verify bootstrap Plan still 9 to add / 0 / 0 (read-only plan), matching
   the frozen baseline.
This GO does not authorize Bootstrap Apply nor infrastructure plan/apply.
