# GATE-09 mapping — 96 planned sessions (2026-12-03)

Status: MAPPED, not reconstructed. Every planned session has a declared status.

| Block | Sessions | Status | Evidence |
|---|---|---|---|
| W1-D1..D7 | 7 | PRE_GATE | WEEK1-ACCEPTANCE.md, 12-final-verification.txt |
| W2-D1..D7 | 7 | PRE_GATE | 39-week2-acceptance.md, 40-week2-capstone.txt, 45-week2-audit.md |
| W3-D1..D7 | 7 | PRE_GATE | 41/42/43 week3 records |
| W4-D1..D7 | 7 | PRE_GATE | 50-57 week4 records, evidence/week4/capstone.json |
| W5-D1..D7 | 7 | PRE_GATE | 58-64 week5 records, W5-CLOSURE-RECORD.md, evidence/week5/capstone |
| W6-D1..W13-L12 | 61 | PASS (gate records) | evidence/plan/sessions/*.json |

Machine-readable: `evidence/plan/pre_gate.json` (35 entries, status PRE_GATE,
evidence class DOC).

## What PRE_GATE means

The 35 W1-W5 sessions were accepted before the gate runner existed. They have
week-level evidence but no per-session command, exit code and digest. They are
recorded as PRE_GATE, never as gated PASS.

## What would upgrade them

For each day: identify the command that proved it at the time, re-run it at the
current commit if still meaningful, and write a record with command, rc, digest
and commit. Historical commands may no longer exist; in that case the record
stays PRE_GATE with the reason.

This closes GATE-09 as "every session mapped"; it does not inflate the gated
count beyond 61.
