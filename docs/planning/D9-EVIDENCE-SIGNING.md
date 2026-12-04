# D9 — evidence signing design

Status: DESIGN — no signing key created.
Date: 2026-12-04

## Problem

PILOT-004 evidence is hash-bound but not signed. The audit chain detects an
inline edit only if the verifier is trusted; an attacker with repo write can
rewrite evidence and recompute hashes. The approval JSON is also just a hash
reference. There is no identity proof that the controller, not the coding agent,
produced the evidence.

## Goals

- Prove the artifact commit and evidence JSON were signed by the controller
  identity, after the gates passed.
- Keep the private key outside every coding-agent process and outside CI.
- Make verification fail closed when `ADF_REQUIRE_SIGNED_EVIDENCE=1`.
- Support rotation and revocation without rewriting history.
- Sign release images separately with keyless OIDC.

## Non-goals

- Signing does not prove the evidence is true; it proves who signed it.
- A signing key is not a human approval. Production authorization stays a policy
  decision (D8).
- No external notarisation in the first step; Rekor can be added later.

## Options

### A. SSH signing (recommended first)
- Git supports `gpg.format ssh`; commits and evidence bytes can be signed with
  `ssh-keygen -Y sign`.
- No GPG agent or web of trust; an `allowed_signers` file is the trust root.
- Easy to rotate: one key per controller identity, overlap window.
- Works locally and in CI verification.
- Weakness: key is a file; protect with filesystem permissions or an agent/HSM.

### B. GPG
- Mature, but heavier key management; agent integration and expiry handling are
  more complex. Use if the owner already has a GPG identity.

### C. Sigstore cosign keyless
- Best for images and attestations; OIDC identity is short-lived.
- Not a natural fit for local evidence JSON unless using cosign sign-blob with an
  OIDC token.
- Use for release artifacts alongside A or B.

### D. External notary / Rekor
- Anchors the signature in a transparency log; detects history rewrite.
- Adds network dependency and privacy considerations. Phase 4, not Phase 0.

Recommendation: A for commits/evidence now; C for release images; D in Phase 4.

## Key custody

- Generate the key on the controller host, not in the agent worktree.
- Private key path: outside the repo, mode 0600; never in an agent environment.
- Public key committed as `ops/keys/allowed_signers` with an identity line:
  `adf-controller ssh-ed25519 AAAA...`
- Key ID and creation date recorded in `docs/security/KEY-REGISTRY.md`.
- Rotation: new key added to allowed_signers; old key marked `valid-before` or
  removed after the overlap window; old evidence still verifies with the old
  public key retained in the registry.
- Revocation: remove from allowed_signers and record the reason; do not rewrite
  old signatures.

## Signing flow

1. Controller finishes all gates and writes `evidence/pilot/<ID>.json`.
2. Canonicalize the JSON: UTF-8, sorted keys, no whitespace ambiguity; write the
   exact bytes to a temp file.
3. Sign:
   `ssh-keygen -Y sign -f "$ADF_SIGNING_KEY" -n adf-evidence evidence/pilot/<ID>.json`
   → `evidence/pilot/<ID>.json.sig`.
4. Sign the artifact commit:
   `git -c gpg.format=ssh -c user.signingkey="$ADF_SIGNING_KEY.pub" commit -S ...`
5. Record signature paths and key ID in the evidence/promotion record.
6. Push; CI verifies signatures before merge.

## Verification flow

`scripts/adf_pilot.py --verify-evidence` gains:

- If `ADF_REQUIRE_SIGNED_EVIDENCE=1` and no `.sig`, fail.
- Verify:
  `ssh-keygen -Y verify -f ops/keys/allowed_signers -I adf-controller -n adf-evidence -s evidence/pilot/<ID>.json.sig < evidence/pilot/<ID>.json`
- Verify the artifact commit signature:
  `git verify-commit <artifact_commit>` with `gpg.ssh.allowedSignersFile`.
- Fail on unknown signer, bad signature, changed evidence, or missing signature.

CI job `verify-evidence-signatures` runs on PRs and main; it does not need the
private key, only allowed_signers.

## Threat model

| Threat | Control |
|---|---|
| Coding agent edits evidence | Key not in agent env; controller signs after gates; hook denies evidence writes |
| Evidence edited after signing | Signature verification fails |
| Commit rewritten | Signed commit + optional Rekor anchor |
| Key stolen | 0600, offline/HSM option, rotation/revocation, audit |
| Signer identity spoofed | allowed_signers pins public key and identity |
| CI compromised | CI only verifies; cannot sign; release signing uses OIDC identity |
| Key loss | Registry + overlap window; old evidence remains verifiable |

## Acceptance tests

- Tamper one byte of signed evidence → verify fails.
- Remove `.sig` with `ADF_REQUIRE_SIGNED_EVIDENCE=1` → verify fails.
- Sign with an unlisted key → verify fails.
- Rotate key; old evidence verifies with old public key; new evidence with new.
- Artifact commit signature verifies; unsigned commit fails when required.
- CI check fails on a throwaway branch with tampered evidence.

## Owner decisions

1. Signing identity name (`adf-controller` or owner name).
2. Key storage: filesystem 0600, SSH agent, or HSM.
3. Change Date/reliance: start with SSH; cosign for images; Rekor in Phase 4.
4. Who may sign: controller service identity only, or owner + controller.
5. Whether `ADF_REQUIRE_SIGNED_EVIDENCE=1` becomes a required CI check.

No key is generated by this document.
