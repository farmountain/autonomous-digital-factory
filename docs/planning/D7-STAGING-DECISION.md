# D7 — staging infrastructure and spend decision

Status: DECISION MEMO — no cloud resource created.
Date: 2026-12-04

## Why this exists

Phase 3 cannot be certified on Tier 0. Local compose/k3d proves logic, not
external identity, TLS, network isolation, managed backups, real egress or a
seven-day SLO. D7 authorizes a small, capped Tier 1 environment.

## What staging must prove

- OIDC login against a real issuer, tenant claim and RBAC.
- A dedicated non-owner, non-superuser, non-BYPASSRLS database role.
- TLS ingress and no public database port.
- Blue/green deploy, bad-release rollback, migration rollback.
- Encrypted backup and restore into a clean database, with measured RPO/RTO.
- Seven consecutive days of synthetic traffic and SLO measurement.
- Secret injection from BWS/secret manager, not files or images.
- Egress allowlist and audit export.

## Options

### Tier 0 — local compose/k3d (current)
Cost: $0 incremental.
Proves: application logic, migrations, container behavior.
Cannot prove: external OIDC, real TLS/DNS, managed backup/PITR, cloud IAM,
network isolation, real SLO traffic.
Verdict: not certifiable.

### Tier 1A — single VM + managed PostgreSQL (recommended first)
Shape: one 4 vCPU / 16 GB VM, 200 GB encrypted disk, managed PostgreSQL
(2 vCPU/8 GB, 100 GB, PITR), object storage for evidence, TLS reverse proxy,
one staging DNS name.
Estimated cost: roughly $80–200/month, provider/region dependent; verify before
purchase. Egress and backup storage are extra.
Pros: simple, cheap, enough for blue/green on one host, real TLS/OIDC/backups.
Cons: single AZ; host loss is a restore drill, not HA; manual patching.
Certification: acceptable for a first controlled staging gate with documented
single-AZ risk.

### Tier 1B — managed Kubernetes
Shape: 3 small nodes or managed control plane, managed PostgreSQL, load balancer,
object storage, OTel collector, HPA/PDB/NetworkPolicy.
Estimated cost: roughly $250–600/month before egress and observability; verify.
Pros: HA, isolation, rolling deploys, production-like.
Cons: cost and operational complexity before the service exists; overkill for a
solo first certification.
Certification: use when D3 flips to HA/multi-AZ or a customer requires it.

## Recommended D7 envelope

- Provider: BytePlus first, because C1 is the first connector and the assessment
  cites the missing real provider. Fall back to AWS/Azure only if BytePlus
  account/region access is blocked.
- Environment: a separate staging account/project, no production data.
- Monthly cap: $150 hard cap for Tier 1A; alert at 50/80/100%; auto-stop or
  destroy on breach. Verify actual provider pricing before provisioning.
- Lifetime: 30 days, then destroy or re-approve.
- Data: synthetic only; no customer data, no production credentials.
- Access: owner + one operator; no shared root; MFA; least privilege.
- Secrets: BWS/secret manager handles; no secret in Terraform state without
  encryption; no secret in logs.
- Network: public ingress only 443; database private; SSH via bastion or provider
  session manager; egress allowlist.
- Backups: automated daily + PITR if managed; restore drill twice.
- Observability: OTel collector, metrics/logs with redaction, 7-day retention.

## Acceptance

- `/healthz` and `/readyz` correct with DB stopped.
- OIDC negative cases fail (expired, wrong issuer/audience, alg none, tenant
  spoof).
- Cross-tenant reads/writes denied through every endpoint class.
- Bad release rolls back automatically within a stated time; migration rollback
  validated with expand/contract.
- Two restore drills, second by another operator using the runbook.
- SLO report covers 7 consecutive days.
- Secret scan of image, logs and Terraform state is clean.
- Cost report stays under the cap; no untagged resources.

## Open decisions for the owner

1. Provider and region: BytePlus which region?
2. Monthly cap: $150, or lower/higher?
3. Lifetime: 30 days or until Phase 4?
4. DNS/domain and TLS ownership.
5. OIDC issuer for staging: Keycloak on the VM, or an external IdP?
6. Who is the second operator for the restore drill?
7. Data classification: synthetic only confirmed?

Until these are answered, D7 remains PENDING and Phase 3 stays blocked. No
resource is created by this memo.
