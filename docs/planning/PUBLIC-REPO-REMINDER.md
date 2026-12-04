# Public repository reminder

Status: TEMPORARY PUBLIC
Since: 2026-12-04
Reason: GitHub rulesets/branch protection are available on public repositories;
the private repo on the current plan returned 403.

Active control: ruleset `main-protection` (id 28725150), required `test` check,
PR required, no force-push or deletion, 0 required approvals for L3.

Revert trigger: after Phase 1 governance is verified, or by 2026-12-18,
whichever comes first.

Before reverting:
- re-run full-history secret scan and confirm no real secret entered history;
- confirm the ruleset state that will be lost on a private Free repo is recorded;
- decide whether to buy GitHub Pro/Team if branch protection must remain.

Revert command (owner only):

    gh repo edit farmountain/autonomous-digital-factory \
      --visibility private \
      --accept-visibility-change-consequences

Do not run this automatically. Record the new visibility, date, and the
resulting governance limitation in docs/planning/DECISIONS.md.
