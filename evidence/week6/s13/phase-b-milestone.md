# Phase B — Operational Trust Infrastructure (separate milestone)

Status: partially started. The TWO OFFLINE slices (2A provider receipts, 2B
immutable runtime) were AUTHORIZED by the GO of 2026-11-13
(evidence/week6/s13/phase-b-2ab-authorization.md) and delivered as
implementation- and component-tested commits df65b98 + 4273415. The offline
INTEGRATION gate (B-Integration, evidence/week6/s13/phase-b-integration.md) was
AUTHORIZED by the verbatim GO "===》 authorised B Integration" and delivered as
the end-to-end evidence-chain verifier in commits d6ec8a4 + f93b210 (offline,
synthetic). The EXTERNAL objectives below still require their own explicit GO,
external infrastructure and credentials, and a separately scoped
synthetic-integration and (later) live-experiment authorization; none of those
are authorized by either offline GO.

## Objectives

1. External witness service — a third-party hosted, append-only witness in a separate
   trust domain, with publish-only runner capability and enforced capacity isolation.
2. Real two-person cryptographic authorization — trust-root/pin changes signed by two
   distinct credentials, protected branch, system-enforced (not policy-only).
3. Independent protected Git hosting — denyNonFastForwards + two-key pre-receive gates
   on infrastructure the runner cannot rewrite.
4. Provider-signed execution receipts — provider-signed request-id + model-snapshot +
   completion-hash receipts stored in CAPTURED meta and verified independently.
5. Deployment-grade immutable runtime — read-only content-addressed image executed as
   the primary runtime, maps/supplementary checks, in a hardened CI/deploy pipeline.
6. Independent verification from ANOTHER trusted environment — clean-clone verifier
   run by a separate identity/host, not the running system.
7. Disaster recovery and trust-root rotation — explicit DR procedures for witness,
   evidence store, and trust-root rotation with two-key authorization.

## Separate-permission model (all authorities distinct)

- Infrastructure deployment (Phase B scope, its own GO)
- Synthetic integration testing (Phase B scope)
- Live experimental execution (NOT granted by any Phase B work)
- Candidate adoption (NOT AUTHORIZED)
- Production policy modification (NOT AUTHORIZED)
- Autonomous learning claims (NOT DEMONSTRATED)

## Deferred / not in Phase B

- Live planner experiments and any self-improvement loop remain separate; they become
  eligible only after Phase B operational trustworthiness is independently verified
  and a fresh, explicit live-experiment authorization is granted.
- Autonomous learning and generalization remain NOT DEMONSTRATED.

Next objective: operational trustworthiness, not more planner calls.
