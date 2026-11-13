# ADF Infrastructure Contract — provider-neutral, five-gate requirement

Version: T0 (aligned with phase-b-ext-stage0-byteplus.md and phase-b-ext-byteplus.md).
Status: DESIGN/DEFINITION. Provisions nothing. BytePlus is the FIRST provider
implementation; Alibaba and AWS are future adapters (not deployments).

This is the single source of what the ADF external trust infrastructure must
satisfy, independent of any cloud provider. Terraform is the deployment framework;
each provider is an adapter that implements this contract. The offline B-Integration
gate stays closed; nothing here changes deployment authorization.

## 1. Provider-neutral interfaces (what every adapter must expose)

An adapter MUST provide a Terraform module implementing these abstract resources:

- `network`  : VPC-equivalent, subnet, and an ingress allow-list (HTTPS-only in;
  restricted to the orchestration host and verifier).
- `compute`  : a minimal, low-uptime compute unit for service endpoints.
- `storage`  : WORM-capable evidence buckets — at least the five B-EXT-1 names
  (adf-raw-evidence, adf-witness-events, adf-sealed-results, adf-audit-logs,
  adf-recovery) — encrypted, non-public, with immutable retention enforced.
- `signing`  : asymmetric SIGN_VERIFY capability for K1..K4 (or an explicit
  adapter delegating to the provider KMS/SDK path). Outputs the provider-side
  key references or, when not Terraform-manageable, declares the adapter.
- `identity` : separate service identities; publish-only witness identity; no
  root for routine workloads.
- `audit`    : immutable/exportable access + management logs; when the provider
  has no native export of this to a separate destination, an explicit adapter.

Portability requirement: an adapter must not reference provider-specific
tricks where the abstract interface suffices. A provider is swappable if moving
from BytePlus to Alibaba/AWS only changes the adapter, not the contract.

## 2. Security invariants (provider-neutral)

I1  The runner/operator identity cannot rewrite sealed evidence, alter witness
     history, or change the verifier's trust configuration.
I2  Witness is publish-only (no delete/force path) and append-only.
I3  K1..K4 key custody is separated; K4 (verifier trust anchor) is NOT operable
     by the identity that controls the witness producer (K1).
I4  Evidence buckets are WORM; an ordinary administrator cannot delete their
     content or weaken retention.
I5  Audit logs are exportable to a separately controlled destination and an
     ordinary admin cannot delete them.
I6  Root credentials are never used for routine workloads (separate operational
     identities).
I7  All evidence-plane access is over authenticated, encrypted transport
     (TLS/HTTPS).

## 3. Acceptance tests required per gate (no offline PASS substitutes)

Each B-EXT gate (1..5) has acceptance tests that the OFFLINE integration suite
(closed at d17dffe) does NOT satisfy — they require the real deployed
infrastructure. An adapter is only "implemented" when it declares these, not
when it merely passes `terraform validate`:

- B-EXT-1: restart/reboot durability, concurrent-write consistency, tamper and
  deletion-attempt rejection, recovery from crash, independent reconstruction
  (from Machine B) without trusting producer summaries.
- B-EXT-2: real server-side two-person authorization (two distinct signing
  identities; single/duplicate key rejected by the HOST, not by policy).
- B-EXT-3: provider-issued asymmetric receipt + validated public-key provenance;
  HMAC is integrity-only, never provider identity.
- B-EXT-4: immutable runtime image executes from content-addressed image;
  clean-admin verification from a separate admin environment.
- B-EXT-5: disaster recovery, trust-root rotation, key loss, witness compromise
  and replay each abort fail-closed; clean-env digest reproduction.

## 4. Five-gate extensibility (how T0 stays minimal but not throwaway)

B-EXT-1 provisions ONLY the witness + evidence plane (network, one compute unit,
storage, identity, audit adapter). Higher gates add, without rebuilding B-EXT-1:

- B-EXT-1 -> B-EXT-2 : the identity surface gains the two-person authorization
  key (K2) and an external-Git-host contract (provider-neutral: the Git host is
  a separate, independently hosted service; Terraform manages only the IAM side).
- B-EXT-1 -> B-EXT-3 : `signing` adds provider-receipt validation; the receipt
  sign key is provider-issued (provider-dependent, handled by the adapter).
- B-EXT-1 -> B-EXT-4 : `compute` deploys the immutable runtime image (already
  the pinned image reference) + clean-admin verifier environment.
- B-EXT-1 -> B-EXT-5 : naming a DR/rotation rehearsal; reuses network/storage/
  audit adapters; adds recovery-role IAM.

The Provider Coverage report lists what each provider natively Terraform-manages
vs what needs an explicit API/SDK adapter, so future-gate work extends adapters
rather than re-architecting the contract.

## 5. Cost / state / plan discipline (provider-neutral)

- Hard ceiling: SGD 50/month for the B-EXT-1 pilot; adapters must not silently
  add resources above the declared inventory. `scripts/validate_terraform.sh` is
  the offline cost/statics gate.
- Terraform state is isolated from evidence buckets (separate backend bucket,
  versioned + encrypted), so IaC bookkeeping never touches sealed evidence.
- Deployment workflow stays separated: plan -> human authorization -> apply ->
  independent inspection -> acceptance testing. An adapter merely defines the
  plan; it never applies on its own.

## 6. Current adapter inventory

- BytePlus B-EXT-1 profile: terraform/ (this contract, providers.tf, network,
  compute, tos_buckets, iam, kms_adapter, outputs, variables, backends doc).
  VALIDATED offline (fmt/validate/no-secret/pin/state-isolation).
- Alibaba: FUTURE adapter — NOT implemented.
- AWS: FUTURE adapter (fallback reference phase-b-ext-aws-blueprint.md) — NOT
  implemented.
No account, credential, resource, apply, or spend exists for any adapter.
