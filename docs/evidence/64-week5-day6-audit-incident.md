# W5-D6 — Audit integrity and incident response

Date: 2026-11-11
Baseline: `fc82f91` (W5-D5)

## Audit

    src/adf/audit/hash_chain.py    index + prev_hash + payload hash, verify()
    src/adf/audit/event_store.py   append-only JSONL that resumes its chain on restart
    src/adf/audit/provenance.py    goal → requirement → … → production outcome

Detected: modified payload (`hash mismatch`), deleted record (`index gap` +
`chain break`), reordered records.

Not detected by hashing alone: a rewritten, internally consistent chain. The test
`test_rewriting_the_whole_chain_is_not_detected_by_hashing_alone` exists to keep
that limitation visible; independent signing keys or a retention-locked store are
required and are not implemented.

A real defect was found while running the tabletop: a second `AuditStore` over an
existing file started a new chain at index 0 and produced a verification failure.
The store now resumes from disk, and `test_restart_resumes_the_existing_chain_
instead_of_forking_it` locks it.

Coverage report: nine required actions (tool.denied, policy.decision,
approval.granted, effect.submitted, effect.reconciled, verification.completed,
release.decision, incident.opened, credential.revoked); `coverage()` lists what is
missing rather than assuming completeness.

## Incident response

Severity mapping: secret leak, unauthorized production operation and evidence
tampering are SEV-1; widespread failure, budget exhaustion and repeated replanning
SEV-2; single workflow and dependency issues SEV-3; cosmetic SEV-4. An unknown
signal defaults to SEV-3, not SEV-4, so a new failure mode is not silently
downgraded.

Containment requires an explicit authorized_by and refuses any action flagged as
destroying evidence. Revocation is recorded separately.

Postmortem validation requires timeline, root cause, corrective actions and owner.

## Tabletop exercises (evidence/week5/incidents/)

| Exercise | Severity | Containment | Audit verified | Postmortem |
|---|---|---|---|---|
| secret-leak | SEV-1 | revoke token, isolate worker, evidence preserved | yes | complete |
| deployment-failure | SEV-2 | halt rollout, restore previous digest | yes | complete |
| infinite-loop | SEV-2 | cancel run, block scope | yes | complete |

Each exercise writes `<name>.json` (incident, containment, postmortem) and
`<name>.audit.jsonl` (verified chain).

## Runbooks

`docs/runbooks/mcp-secret-leakage.md`, `deployment-failure.md`,
`infinite-agent-loop.md`, `database-outage.md` — each states detect, contain,
preserve, assess, recover, postmortem, and each keeps "do not fabricate state" or
"do not delete evidence" explicit.

## Acceptance criteria

| Criterion | Evidence | Verdict |
|---|---|---|
| Critical actions have audit records | coverage() + tabletop audit files | PASS |
| Tampering, deletion and reordering detected | 3 tests | PASS |
| Hashing not misrepresented as proof of truth | explicit test + docstring | PASS |
| Containment preserves evidence | construction + apply-time guards | PASS |
| Credential revocation recorded | containment report | PASS |
| Affected tenants/workflows identified | postmortem fields, tabletop data | PASS |
| Three exercises with records and postmortems | tabletop outputs | PASS |
| Diagnostic ≠ runtime-authoritative | carried from Week 4; events are not authorization | PASS |

## Limits

1. The audit store is local JSONL; no retention lock, no independent checkpoint, no
   external notarisation.
2. Signing keys are not integrated; tamper-evidence is intra-chain only.
3. Tabletop exercises are scripted scenarios, not live drills with real operators.
4. No SIEM integration or paging; alerts are configuration, not delivery.
