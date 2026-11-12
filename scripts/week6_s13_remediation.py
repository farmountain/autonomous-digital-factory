"""W6-S13-R1 Workstream 5: offline evidence reconciliation + correction record.

Computes corrected S12 cost figures from the committed ledger, classifies prior
claims as INVALID / UNSETTLED / STILL-VALID, and writes the correction record. It
never rewrites historical raw observations and never reclassifies the legacy
INCONCLUSIVE runs (their raw bytes were not retained).

Zero live calls.
"""

from __future__ import annotations

import json
from pathlib import Path

from adf.governance.cost_accounting import (
    BillingReconciliation,
    aggregate_cost_per_tasks,
    cost_per_accepted_task,
)

S12 = Path("evidence/week6/s12")
S13 = Path("evidence/week6/s13")


def main() -> int:
    S13.mkdir(parents=True, exist_ok=True)
    records = json.loads((S12 / "records.json").read_text())
    total_cost = round(sum(r["cost_usd"] or 0 for r in records), 6)

    per_arm = {}
    for arm in ("baseline", "candidate"):
        rows = [r for r in records if r["arm"] == arm]
        cost = round(sum(r["cost_usd"] or 0 for r in rows), 6)
        tasks = sum(r["task_count"] for r in rows if r["valid"])
        cpat = cost_per_accepted_task(cost, tasks)
        per_arm[arm] = {
            "total_cost_usd": cost,
            "accepted_tasks_units": tasks,
            "cost_per_accepted_task_usd": round(cpat, 6) if cpat is not None else None,
        }

    prior_pooled = {
        arm: round(
            aggregate_cost_per_tasks(
                total_cost, {arm: per_arm[arm]["accepted_tasks_units"]}
            ),
            6,
        )
        for arm in per_arm
    }

    rr = BillingReconciliation()
    rr.record_arithmetic(True)
    rr.record_billing(False, "provider usage capture not yet implemented (M1)")

    correction = {
        "header": {
            "remediation": "W6-S13-R1",
            "live_calls": 0,
            "source_ledger": "evidence/week6/s12/records.json",
            "source_audit": "evidence/week6/s12/audit.json",
        },
        "cost_accounting": {
            "per_arm_corrected": per_arm,
            "prior_invalid_pooled_formula": prior_pooled,
            "billing_reconciliation": {
                "arithmetic_reconciled": rr.arithmetic_reconciled,
                "billing_reconciled": rr.billing_reconciled,
                "note": rr.note,
            },
        },
        "claim_disposition": {
            "INVALID": [
                "S12 cost-per-accepted-task advantage (aggregate pooled formula): "
                "denominator bug and plan-length-vs-acceptance conflation (M6)",
                "S12 provenance baseline 'INVALID' rejection: actually INCONCLUSIVE "
                "with no retained raw bytes (B2/M6)",
            ],
            "UNSETTLED": [
                "S12 root finding 'extraction/format': raw bytes absent; short-run "
                "signature suggests refusal/truncation, but untestable offline (B2)",
                "whether the candidate prompt improves anything: comparative "
                "improvement NOT ESTABLISHED",
            ],
            "STILL_VALID": [
                "24-run ledger with 24 unique run ids and correct pairing",
                "negative and inconclusive evidence retained in the denominator",
                "pre-registration source constants predated execution (but on-disk "
                "artifact did not; now enforced)",
            ],
        },
        "legacy_retention": (
            "Original S12 records and audit are preserved unmodified; this record "
            "supersedes interpretations, never the underlying observations. The "
            "baseline INCONCLUSIVE runs remain INCONCLUSIVE until their raw bytes "
            "can be examined."
        ),
    }

    (S13 / "correction-record.json").write_text(
        json.dumps(correction, indent=2, sort_keys=True) + "\n"
    )

    print(
        "baseline $",
        per_arm["baseline"]["cost_per_accepted_task_usd"],
        "candidate $",
        per_arm["candidate"]["cost_per_accepted_task_usd"],
    )
    print(
        "prior-pooled baseline $",
        prior_pooled["baseline"],
        "candidate $",
        prior_pooled["candidate"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
