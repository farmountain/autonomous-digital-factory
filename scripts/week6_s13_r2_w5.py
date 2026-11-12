"""W6-S13-R2-W5: financial correction. Publishes correction-record-v2 with the
corrected pooled figures and immutable lineage to v1. The original
correction-record.json (with its incorrect pooled figures) is PRESERVED; v2
supersedes its interpretation via recorded hashes. Zero live calls.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from adf.governance.cost_accounting import (
    BillingReconciliation,
    cost_per_accepted_task,
    cost_pooled_prior,
)

S12 = Path("evidence/week6/s12")
S13 = Path("evidence/week6/s13")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    S13.mkdir(parents=True, exist_ok=True)
    records = json.loads((S12 / "records.json").read_text())

    v1_path = S13 / "correction-record.json"
    v1_sha = sha256_file(v1_path)

    total_cost = round(sum(r["cost_usd"] or 0 for r in records), 6)
    per_arm = {}
    for arm in ("baseline", "candidate"):
        rows = [r for r in records if r["arm"] == arm]
        cost = round(sum(r["cost_usd"] or 0 for r in rows), 6)
        tasks = sum(r["task_count"] for r in rows if r["valid"])
        cpat = cost_per_accepted_task(cost, tasks)
        pooled = cost_pooled_prior(total_cost, 2, tasks)
        per_arm[arm] = {
            "total_cost_usd": cost,
            "accepted_tasks_units": tasks,
            "cost_per_accepted_task_usd": round(cpat, 6) if cpat is not None else None,
            "prior_pooled_corrected_usd": round(pooled, 6)
            if pooled is not None
            else None,
        }

    # arithmetic reconciliation computed from the ledger, not hardcoded
    per_run_sum = round(sum(r["cost_usd"] or 0 for r in records), 6)
    arm_totals_sum = round(
        per_arm["baseline"]["total_cost_usd"] + per_arm["candidate"]["total_cost_usd"],
        6,
    )
    arithmetic_reconciled = (
        abs(per_run_sum - total_cost) < 1e-6 and abs(arm_totals_sum - total_cost) < 1e-6
    )

    rr = BillingReconciliation()
    rr.record_arithmetic(arithmetic_reconciled)
    rr.record_billing(
        False,
        "provider usage capture not yet implemented (M1/G7); billing remains open",
    )

    correction_v2 = {
        "version": "2",
        "supersedes": {"path": str(v1_path), "sha256": v1_sha},
        "reason_for_supersede": (
            "v1 reported incorrect 'prior invalid pooled' figures ($0.020195 / "
            "$0.015427) by dividing the pooled total by one arm instead of two; "
            "correct values are $0.010098 (baseline) and $0.007713 (candidate). "
            "The original v1 is preserved; this record supersedes its interpretation "
            "only, never the underlying S12 observations."
        ),
        "cost_accounting": {
            "per_arm_corrected": {
                arm: {k: v for k, v in d.items() if k != "prior_pooled_corrected_usd"}
                for arm, d in per_arm.items()
            },
            "prior_pooled_corrected_values_usd": {
                "baseline": per_arm["baseline"]["prior_pooled_corrected_usd"],
                "candidate": per_arm["candidate"]["prior_pooled_corrected_usd"],
            },
            "billing_reconciliation": {
                "arithmetic_reconciled": rr.arithmetic_reconciled,
                "billing_reconciled": rr.billing_reconciled,
                "note": rr.note,
            },
        },
        "interpretation": {
            "previous_claimed_cost_advantage": "INVALID",
            "corrected_per_arm": (
                "candidate marginally more expensive "
                "(baseline $0.008679 vs candidate $0.008797)"
            ),
            "billing": "no reconciled billing established",
        },
    }

    (S13 / "correction-record-v2.json").write_text(
        json.dumps(correction_v2, indent=2, sort_keys=True) + "\n"
    )

    print(
        "cpat baseline",
        per_arm["baseline"]["cost_per_accepted_task_usd"],
        "candidate",
        per_arm["candidate"]["cost_per_accepted_task_usd"],
    )
    print(
        "pooled corrected baseline",
        per_arm["baseline"]["prior_pooled_corrected_usd"],
        "candidate",
        per_arm["candidate"]["prior_pooled_corrected_usd"],
    )
    print("arithmetic_reconciled", arithmetic_reconciled)
    return 0 if arithmetic_reconciled else 1


if __name__ == "__main__":
    raise SystemExit(main())
