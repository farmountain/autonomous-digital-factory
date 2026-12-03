# Session reconciliation — plan sessions vs gate records (2026-12-01)

The plan contains 96 sessions: W1-W12 at 7 days each (84) plus bonus W13 at 12
labs. The gate runner covers 61 of them. This document explains the difference
and stops SAC-1 from being read as "all sessions".

| Block | Sessions | Gate records | Evidence form |
|---|---|---|---|
| W1-W5 | 35 | none (pre-gate) | day-level documents in `docs/evidence/` (75 files) and `evidence/week5/` (F01-F12 capstone) |
| W6-W12 | 49 | 49 JSON records | `evidence/plan/sessions/W6..W12-*.json`, runner 2.0 with commit + output digest |
| W13 | 12 | 12 JSON records | `evidence/plan/sessions/W13-L*.json` |
| **Total** | **96** | **61** | |

## What this means

- SAC-1 is **61/61 of the sessions that have executable gate records**, not 96/96.
- W1-W5 were accepted before the gate runner existed. Their evidence is real but
  coarser: run logs, CI simulations, fault matrices and closure records, not one
  machine-recorded acceptance record per session.
- Reconstructing 35 session-level records is an open action (GATE-09 in the
  acceptance test plan). Until then, W1-W5 must be reported as "day-level
  evidence, not session-gated", never as gated PASS.

## Why it was not silently inflated

Claiming "96/96" would require inventing 35 gate records. The charter, plan status
and README now say 61 gated sessions. The gap is visible in
`evidence/plan/status.json` because the manifest only contains W6-W13.

## Open action

For each W1-W5 day, write one record with: command, exit code, output digest,
commit, and the day-level evidence file it came from. Only then can the count
become 96/96. This is documentation work, not new capability.
