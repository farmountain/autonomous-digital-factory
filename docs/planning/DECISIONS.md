# Production decisions

Date: 2026-12-04
Owner instruction: "setup and fulfill the below accordingly" (validation blockers).
This records what is authorized, what is pending, and what is explicitly not
authorized. It does not authorize cloud spend or production deployment.

| ID | Decision | Status | Value / note |
|---|---|---|---|
| D1 | GitHub plan | DECIDED | Repository made PUBLIC temporarily. Main ruleset id 28725150 is active: PR + test check, no force-push/deletion, 0 approvals for L3. Revisit visibility later. |
| D2 | License | DECIDED | Business Source License 1.1; Change License GPL-2.0-or-later; Change Date 2030-12-04. Legal review still advised for the Additional Use Grant. |
| D3 | Runtime target | DECIDED | Single-node blue/green first, 12-factor; Kubernetes later. |
| D4 | Cloud after BytePlus | DEFERRED | Decide after ADR-DEPLOY-001; no provider chosen. |
| D5 | CodeRabbit | DECIDED | Free CLI only, disabled by default, advisory; no purchase. |
| D6 | Identity provider | DECIDED | Generic OIDC; Keycloak in CI; production IdP is customer-specific. |
| D7 | Staging infrastructure | PENDING | No cloud credentials or spend authorized. Phase 3 blocked. |
| D8 | Production promotion | POLICY | L3 auto-merge for verified code is authorized for this setup. Production auto-deploy is false. Production approval remains false. |
| D9 | Evidence signing | DESIGNED | SSH signing design in docs/planning/D9-EVIDENCE-SIGNING.md; no key created. Execution still pending. |
| D10 | Pilot budget policy | DECIDED | Per-attempt cap, cumulative 2x approved, maximum 3 attempts. |

## Authorization boundary

- Authorized: Phase 0 repository setup, code-graph baseline, ledger, task cards,
  policy-authorized merge of an already-verified pilot, Gate A/CI evidence.
- Not authorized: GitHub plan purchase, license selection, cloud resources or
  credentials, paid CodeRabbit, production deployment, production approval.
- Any change to this table needs an explicit owner decision recorded here.
