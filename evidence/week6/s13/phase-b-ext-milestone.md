# Phase B — External Operational Trust Validation (milestone design, NOT yet GO)

Status: DESIGN SCAFFOLD ONLY. This document defines the next milestone — the
external deployment phase that follows the closed OFFLINE B-Integration gate. It
is authored to make explicit, for each gate, WHAT must be validated, HOW it will
be evidenced, and the scope each gate's own GO must carry. It does NOT authorize
any external deployment, live execution, provider signing, hosting purchase,
credential provision, or infrastructure change.

Design authored at offline checkpoint d17dffe (B-Integration PASS, offline).

## Relationship to what is closed

The offline B-Integration gate (d17dffe) closed the LOCAL evidence-verification
chain: witness mechanics, receipt verification, immutable runtime mechanism,
end-to-end lifecycle, independent reconstruction, and adversarial offline
assurance (O1-O7 + I1-I2). Its PASS is exactly bounded to that: the I1/I2 closures
are same-repository / same-machine harness demonstrations. This milestone names
the four trust boundaries that the offline gate could not reach and must now be
validated against REAL external infrastructure:

  B1. Provider authenticity — the receipt signer's key provenance and identity.
  B2. Witness independence — a separately administered witness trust domain.
  B3. Protected hosting — external Git + real two-person authorization.
  B4. Runtime independence — deployment-grade immutable execution + clean-admin
      verification.

## Milestone objective

Demonstrate, with independently-held external evidence, that the offline
evidence-verification chain holds when the trust material and infrastructure are
NOT under the ADF producer's administrative control. An offline PASS does not
become an operational claim until each B-EXT gate below is independently evidenced
against external infrastructure and separately approved.

## Gate structure — each gate gets its own GO

The milestone is split into five independently authorized gates. Each gate:

- is authorized by its own explicit GO (never by this design doc),
- has its own acceptance criteria (below),
- requires external evidence produced against real infrastructure,
- is independently reviewed before the next gate is authorized,
- does NOT, by itself, authorize live planner experiments, candidate adoption,
  or production policy modification.

No gate may use the offline harness closures as its evidence; each requires new
external-deployment evidence.

## B-EXT-1 — External witness service (durability, authentication, independence)

Acceptance criteria (must be evidenced against a deployed, separately hosted and
administered append-only witness, not the localhost service):
- Durability: published entries survive process termination, container restart
  and host reboot; the witness store survives independently of the runner.
- Concurrency: concurrent publishing (>=2 threads/processes) never produces
  duplicate, missing or inconsistent sequence numbers.
- Integrity: entries are hash-chained or otherwise independently verifiable.
- Authentication: unauthorized publishers (no valid publish credential) cannot
  write; the runner holds a publish-only capability with no delete/force path.
- Transport: inter-hosts publishing uses authenticated, encrypted transport.
- Recovery: partial writes, disk exhaustion and interrupted publishing fail closed.
- Independent verification: a verifier on a SEPARATE host reconstructs the complete
  witness history WITHOUT trusting the witness's own summary endpoints.
- Trust domain: the witness runs under a different OS user / host than the runner
  (admin independence).

GO form: authorize B-EXT-1 (external witness service deployment + validation),
naming the host/admin boundary, the credential holder, and the evidence location.

## B-EXT-2 — External protected Git hosting + real two-person authorization

Acceptance criteria (against independently hosted, protected infrastructure):
- denyNonFastForwards and a protected main branch are enforced server-side by the
  host (not by a hook the runner controls).
- A trust-root / pin change requires TWO DISTINCT review signatures; a single- or
  duplicate-key attempt is REJECTED by the host's rule, not by policy text.
- Credentials are independently administered and custody is separated; the runner
  cannot rewrite the trust root.
- Clean-clone pin re-derivation from a separately administered machine yields the
  same pinned state.
- The host itself is not rewriteable by the ADF runner's OS user.

GO form: authorize B-EXT-2, naming the external host, the two key custodians, and
the rule enforcement mechanism.

## B-EXT-3 — Provider-issued execution receipts + key provenance

Acceptance criteria:
- The signing key's provenance is independently validated (cert/key chain from a
  known provider identity, not a shared-secret constant).
- A provider-issued asymmetric signature over request-id + model snapshot +
  completion hash verifies against the provider's validated public key.
- Receipt semantics are established: the provider's receipt is demonstrated to
  describe the executed request (provider-supported attestation is the gold
  standard; document which is met).
- The shared-secret HMAC mechanism is recorded as integrity-under-secret ONLY and
  is explicitly NOT the provider-authenticity mechanism.
- Rejection: a receipt signed by any key other than the validated provider key is
  rejected.

GO form: authorize B-EXT-3, naming the provider, the key-custody arrangement and
the attestation standard being validated.

## B-EXT-4 — Deployment-grade immutable runtime + clean-admin verification

Acceptance criteria:
- The primary runtime executes from a read-only, content-addressed deployment-grade
  image (interpreter + pinned modules + native wheels + stdlib pinned).
- user-site / .pth / sitecustomize / PYTHONPATH are disabled in the image; maps/
  supplementary checks are secondary.
- An unexpected .so / wrapper / sitecustomize after start aborts the run and counts
  a failure.
- The image manifest is itself pinned in the independently-held trust root.
- Clean-admin verification: a verifier running under a SEPARATELY administered
  administrative environment (not the runner's) reconstructs and re-verifies the
  evidence without the producer's summaries.

GO form: authorize B-EXT-4, naming the image build/registry pipeline, the admin
boundary for the clean verification, and the deployment target.

## B-EXT-5 — Disaster recovery, trust-root rotation, adversarial operational rehearsal

Acceptance criteria (live-operational, adversarial):
- Explicit, demonstrated DR procedures for the witness, the evidence store and the
  trust root, exercised and evidenced (restore-to-a-clean-state).
- Trust-root rotation performed with real two-person authorization and verified
  clean-clone re-derivation.
- A hosted adversarial rehearsal simulates force-push, witness compromise, key loss
  and replay, and each aborts fail-closed; the rehearsal output is recorded.
- After every recovery/rotation step, the complete evidence digest is reproduced
  from a clean environment.

GO form: authorize B-EXT-5, naming the rehearsal scope and the DR evidence.

## Cross-cutting (applies to all five gates)

- Each GO must be an explicit imperative token naming the gate and its scope;
  a recommendation is not a GO (program convention).
- Each gate's acceptance is evidenced by real external output + an independent
  reviewer verdict; a green offline suite is not its evidence.
- Completing all five gates does NOT authorize live planner experiments, candidate
  adoption, or production policy modification; those each keep their own GO.
- Autonomous-learning claims remain NOT DEMONSTRATED until an explicit separate
  authorization.

## Not in scope of this design

This document deploys nothing, issues no receipts, creates no credentials, owns no
hosting, and changes no policy. It exists solely to make the external milestone's
acceptance criteria and GO structure explicit before any gate is considered.

## Current governance state (unchanged by this design)

- Offline B-Integration: CLOSED (PASS at d17dffe).
- External infrastructure deployment: NOT AUTHORIZED (per-gate GO required).
- Live planner execution, candidate adoption, production policy modification:
  NOT AUTHORIZED.
- Autonomous learning: NOT DEMONSTRATED.
