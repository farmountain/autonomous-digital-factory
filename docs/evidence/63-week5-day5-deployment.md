# W5-D5 — Deployment governance and rollback

Date: 2026-11-11
Baseline: `d90f8d2` (W5-D4)

## Release rule

    ReleaseAllowed = Q ∧ S ∧ T ∧ E ∧ A ∧ R

- Q quality, S security, T tests, E evidence, R rollback are `GateEvidence`;
  a passing gate without an evidence reference is rejected at construction.
- A authorization is a separate object and is never satisfied by a gate claim.
- Authorization binds artifact digest, environment, scope and policy version.
  A mismatch in any one denies.
- Release identity must be a SERVICE identity; an AGENT identity is denied.
- Missing authorization denies; there is no default approval.

Decision is emitted as `release.decision` with allowed, reasons, digest and
environment, so a refusal is auditable.

## Artifact identity

`Artifact.from_directory()` hashes each included file and derives one digest over
the sorted manifest. `verify()` returns missing/modified files; a tag or branch is
never the identity of a release.

## Canary

Policy: stages ending at 100, `max_error_rate` (default 1%), `min_samples`
(default 100). Verdicts: CONTINUE, ROLLOUT, HALT, INSUFFICIENT. With fewer than
`min_samples` observations the verdict is INSUFFICIENT, never a promotion. A
breach at any measured stage halts at that stage.

## Rollback

- Refuses to cross a destructive migration (schema compatibility check).
- In-flight workflows must be acknowledged explicitly.
- `irreversible_effects` are listed and `claims_effects_undone` is always False:
  reverting code does not reverse an external business effect.
- `assert_ready()` raises rather than returning a warning.

## Acceptance criteria

| Criterion | Test | Verdict |
|---|---|---|
| Failed or missing critical gate blocks release | `test_missing_gate_blocks_release`, `test_failed_gate_blocks_release` | PASS |
| Artifact digest matches the tested artefact | `test_artifact_digest_changes_when_a_file_changes`, `test_artifact_verify_reports_missing_files` | PASS |
| Deployment identity separate from agent identity | `test_release_identity_must_be_a_service_identity` | PASS |
| Approval binds artifact, environment, scope | `test_authorization_must_bind_the_exact_artifact`, `test_authorization_must_bind_environment_and_scope` | PASS |
| Canary failure stops rollout | `test_canary_halts_on_error_rate_breach` | PASS |
| Rollback tested, not documented | rollback tests (ready, destructive, in-flight) | PASS at policy level |
| Schema compatibility verified | `test_rollback_refuses_destructive_migration` | PASS at policy level |
| Rollback does not claim to undo external effects | `test_rollback_ready_with_declared_irreversible_effects` | PASS |
| 100% statement/branch on `adf.deployment` | coverage run | PASS (185 stmts, 62 branches) |

## Honest limits

1. No real deployment happens: gates evaluate supplied evidence, they do not run
   the pipeline. CI here is the existing GitHub workflow, not a release pipeline.
2. Canary metrics are supplied as `StageResult` values; nothing scrapes a live
   deployment.
3. Rollback is a plan check, not an executed rollback against a database.
4. SBOM generation, image signing and provenance attestation are not implemented.
5. Production release identity is NOT TESTED; the SERVICE identity is a string
   in a fixture, not an OIDC subject.
