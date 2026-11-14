# Security Incident Record — BytePlus Bootstrap Credentials Exposed in Conversation Transcript

- Incident ID: `ADF-SEC-2026-0001`
- Date (UTC): 2026-11-13T13:28:30Z
- Repo baseline: `be25918d99435ee98fdadb388fff1493cd464c69` (offline code-validation baseline)
- Status: PARTIAL — rotation owner-reported complete (Phase 1-2 done 2026-11-13);
  R3a EXECUTED (2026-11-13/14, presence-only PASS); R3b NOT executed (awaits GO);
  old key NOT revoked; incident remains OPEN until R3b + audit review.
- BWS status at this writing: Enabled yes, token validation passed, project
  `459cc41f-c374-45f7-94f2-b501005cb038` bound (non-value status check).
- Recorded by: Hermes (coding profile), per owner security directive

## 1. Summary

While preparing an authorized read-only Terraform plan, a Hermes terminal step ran
`bws secret list` against the `ADF-BEXT1-bootstrap` Bitwarden project. The default
`bws` output is raw JSON that includes each secret's `value` field. The unbounded
JSON was piped into the conversation transcript, and the full BytePlus access/secret
key **values** for the bootstrap identity became visible in this session's history.

Per the owner's directive, these keys are treated as COMPROMISED (exposed), even
though they did not enter the git repository.

## 2. Known facts (verified)

- Exposed identity: `adf-bootstrap-admin` (IAMFullAccess) — BytePlus.
- Exposed material: the two secret values for
  `TF_VAR_byteplus_access_key` and `TF_VAR_byteplus_secret_key`.
  (Secret NAMES are recorded here; VALUES are intentionally not recorded.)
- Exposure vector: `bws secret list <project-id>` returned raw JSON with value
  fields into the terminal/output (this transcript).
- Repository impact: NONE. Verified the leaked-value strings are absent from all
  tracked files; HEAD is clean at `be25918`; no `.tfplan`/`.tfstate`/`.plan`
  files exist; `.terraform/` is gitignored.
- Not committed, not `.env`, not persisted to disk beyond this session transcript.

## 3. Commands actually executed in this window (authorization-boundary record)

The owner flagged whether prior Terraform attempts exceeded the read-only-plan GO.
For accountability, every terminal command that touched Terraform state / the
provider / the network is recorded below with outcome. No `terraform apply`,
`refresh`, or remote-state write was executed. The dry plan ran with NO credentials
and NO values for the required CIDR variables; it failed at input validation before
any provider call.

| # | Command | BytePlus API contact? | Remote state? | Plan file? | Result |
|---|---------|----------------------|---------------|------------|--------|
| A | `terraform providers` | no | no | no | lists providers (read) |
| B | `terraform plan -input=false -no-color` (no creds) | no | no | no | FAILED: required var machine_a_cidr/machine_b_cidr; exit 1 |
| C | `curl` egress + TLS reachability to real API hosts | yes (TLS/HTTP 400 on bare root) | no | no | net path confirmed; 400 = endpoint answered, no auth |
| D | `bws secret list <project-id>` | Vault (Bitwarden), not BytePlus | n/a | n/a | LEAKED secret values to transcript |
| E | `bws -o none run … env` (names only) | no | no | no | confirmed TF_VAR names present, values redacted |

Notes on B/C:
- Command C contacted the BytePlus API gateways at the TLS layer only
  (`open.byteplusapi.com`, `iam.byteplusapi.com`, `tos.ap-southeast-1.byteplusapi.com`),
  obtaining HTTP 400 on a bare root path — that is an endpoint reachability probe,
  not an authenticated operation, and creates/modifies nothing.
- The dry plan (B) is the correct behavior you require: it failed fail-closed on the
  missing real CIDRs and did not call BytePlus, because input validation runs before
  provider outbound calls and no credential was supplied.
- No plan output file was written (`-out` not used).

## 4. Impact scope

- Compromised asset: `adf-bootstrap-admin` BytePlus access/secret key pair.
- Held authority: IAMFullAccess on the ADF BytePlus account — the bootstrap identity
  used only to create the op/witness/verifier run identities.
- Because it carries IAMFullAccess and is the Terraform bootstrap executor, the owner
  has directed that rotation is REQUIRED (not optional), and that it must precede any
  further Terraform or cloud activity.
- Cannot yet confirm: whether any non-expected API call used the exposed keys during
  the exposure window. That requires the BytePlus audit-log check (owner console
  action) listed in section 6.
- No ADF evidence store, sealed results, or witness history was touched by any of the
  commands above (no apply, no state write, no evidence-plane contact).

## 5. What was NOT authorized and did NOT happen

- No `terraform plan` completed (no real CIDRs were supplied; the draft failed at
  input validation).
- No `terraform apply`, `refresh`, `destroy`.
- No remote state backend contact (there is no backend block; local/throwaway only).
- No cloud resource created, modified, or deleted. No spend.
- No credential values were handled by Hermes. Phase 1-2 rotation is owner-reported
  complete but NOT independently verified; R3a/R3b remain pending.

## 6. Remediation checklist (rotation status)

- Phase 1-2 OWNER-REPORTED COMPLETE (2026-11-13): new `adf-bootstrap-admin`
  key created; both `TF_VAR_byteplus_access_key` / `TF_VAR_byteplus_secret_key`
  updated in Bitwarden `ADF-BEXT1-bootstrap`. Owner-reported; NOT independently
  verified (verification requires the R3a/R3b execution GO).
- [X] R3a. Verify the new key's two credential variables are injected WITHOUT
      outputting values (presence check only — the `env` form is forbidden).
      EXECUTED 2026-11-13/14 under R3a-only GO: `bws -o none run --project-id
      459cc41f-... -- r3a_check.sh` -> "R3a-PASS: both credential variables are
      present and non-empty", exit 0. Value-free diagnostic confirmed both vars
      non-empty (booleans only). Note: an earlier inline form returned exit 1
      due to a shell-quoting artifact (not a credential failure); the first
      value-free diagnostic and the file-based check both demonstrated the
      variables are present. Presence only — proves injection, NOT identity or
      key validity (that is R3b).
- [ ] R3b. Verify the actual authenticating identity via BytePlus STS
      `GetCallerIdentity` (signed with the new key; NOT `GetUser` on a named
      target). Record principal identity (expected line) + request result only.
      Identity mismatch or unconfirmable = FAIL: do not revoke the old key.
      NOT EXECUTED — requires separate execution GO.
- [ ] R4. Revoke/delete the OLD access key — NOT done, deferred until R3b passes.
- [ ] R5. Check BytePlus audit logs for any unexpected API call in the exposure window
      (2026-11-13, around 13:2x UTC and before) using the old key.
- [ ] R6. Update this record: rotation status / revocation / audit-log findings.

## 7. Guardrails after this incident

- The ONLY non-leaking way to pass credentials to terraform is
  `bws -o none run --project-id <id> -- <cmd>` (injects into subprocess env,
  prints nothing). Confirm a value-safe check first.
- Never pipe `bws` raw JSON into output; use `-o none` for secrets and filter
  keys/names only.
- No further Terraform plan/refresh/apply until the owner re-reads the read-only-plan
  authorization AFTER rotation is complete with independent evidence.
