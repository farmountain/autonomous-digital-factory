# Production decisions

Date: 2026-12-04
Owner instruction: "setup and fulfill the below accordingly" (validation blockers).
This records what is authorized, what is pending, and what is explicitly not
authorized. It does not buy a plan, choose a license or authorize cloud spend.

| ID | Decision | Status | Value / note |
|---|---|---|---|
| D1 | GitHub plan | PENDING | Private repo currently returns 403 for rulesets. Pro/Team/public choice needed before Phase 1. |
| D2 | License | PENDING | No license chosen. Legal owner must choose; no distribution change. |
| D3 | Runtime target | DECIDED | Single-node blue/green first, 12-factor; Kubernetes later. |
| D4 | Cloud after BytePlus | DEFERRED | Decide after ADR-DEPLOY-001; no provider chosen. |
| D5 | CodeRabbit | DECIDED | Free CLI only, disabled by default, advisory; no purchase. |
| D6 | Identity provider | DECIDED | Generic OIDC; Keycloak in CI; production IdP is customer-specific. |
| D7 | Staging infrastructure | PENDING | No cloud credentials or spend authorized. Phase 3 blocked. |
| D8 | Production promotion | POLICY | L3 auto-merge for verified code is authorized for this setup. Production auto-deploy is false. Production approval remains false. |
| D9 | Evidence signing | PENDING | SSH signing key not created/authorized. Evidence remains hash-bound only. |
| D10 | Pilot budget policy | DECIDED | Per-attempt cap, cumulative 2x approved, maximum 3 attempts. |

## Authorization boundary

- Authorized: Phase 0 repository setup, code-graph baseline, ledger, task cards,
  policy-authorized merge of an already-verified pilot, Gate A/CI evidence.
- Not authorized: GitHub plan purchase, license selection, cloud resources or
  credentials, paid CodeRabbit, production deployment, production approval.
- Any change to this table needs an explicit owner decision recorded here.
