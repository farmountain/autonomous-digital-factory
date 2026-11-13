# Phase B — slice 1 record: external witness SERVICE + two-person protected hosting

Commit: 2924f57a · CI 43238063893 (success). Scope: local service mechanics,
synthetic-only. Docs + code: external witness service (real localhost HTTP, stdlib
only).

## External witness service (real, synthetic-only, LOCALLY validated)

- src/adf/control/witness_service.py: a standalone ThreadingHTTPServer exposing
  /publish (append-only, returns index), /rewrite (denyNonFastForwards -> 403, the
  published value stays unchanged), /shortfall?n= (published count + shortfall),
  /witnessed (count). Client is publish-only: no rewrite/force path.
- tests/test_phase_b_witness_service.py: real localhost HTTP round-trips — append-only
  counting, shortfall detection vs declared schedule, rewrite denial (entry unchanged),
  and genuine client/server network separation incl. a refused-connection check.

## Two-person protected hosting — EVIDENCE CORRECTION (required by review)

Prior statement (overstated):
  "Two-person protected hosting is already provisioned and validated (Phase A/I3)."

Corrected statement (recorded in the Phase B ledger):
  Local two-key protected Git mechanics were validated during Phase A/I3 (a local bare
  repository, a pre-receive hook enforcing two DISTINCT signing keys, force-push
  rejection, clean-clone verification). External protected hosting, independently
  administered credentials, and a separate trust domain remain UNVALIDATED.

Future reviewers must not mistake local rehearsal for external infrastructure
validation.

## What Slice 1 does and does not establish

Established at the local level: real HTTP witness service (append-only publishing,
rewrite rejection, shortfall detection, publish-only client, client/server separation).
NOT established: external witness trust domain, production-grade witness deployment.
Passing tests + successful CI are implementation evidence; they do not independently
establish the security properties of a DEPLOYED witness service.

## External-deployment acceptance criteria (required before any external deployment)

1. Durability: published entries survive process termination and restart.
2. Concurrency: concurrent publishing cannot produce duplicate, missing, or
   inconsistent sequence numbers.
3. Integrity: entries are hash-chained or otherwise independently verifiable.
4. Authentication: unauthorized publishers cannot write to the service.
5. Transport security: external deployment uses authenticated, encrypted transport.
6. Recovery: partial writes, disk exhaustion, and interrupted publishing fail closed.
7. Independent verification: a separate verifier can reconstruct the complete witness
   history without trusting the service's own summary endpoints.

The localhost tests do not establish these external-deployment properties by
themselves; evidence of each must be shown explicitly before external deployment.

## Separation of authority (Phase B record)

- This slice exercises the enforcement MECHANICS on local infrastructure with
  synthetic requests. It does NOT deploy a third-party hosted witness, real two-person
  credentials on an external protected branch, or provider signing keys.
- Slice 2A (provider execution receipts) and Slice 2B (immutable runtime): SEPARATE
  offline tasks, developed and tested with synthetic receipts and local images.
  AUTHORIZED by the GO of 2026-11-13 (record: evidence/week6/s13/phase-b-2ab-authorization.md);
  delivered in commits df65b98 + 4273415 as implementation- and component-tested
  (NOT yet operationally validated; external deployment remains NOT AUTHORIZED).
- Live planner execution, candidate adoption, production policy modification: NOT
  AUTHORIZED. Autonomous-learning claims: NOT DEMONSTRATED.
