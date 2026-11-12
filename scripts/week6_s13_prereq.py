"""W6-S13 pre-execution prerequisite: offline reconciliation + parser-diagnosis
gap. NO live calls.

Reconciles per-run cost from the committed S12 ledger and records the parser-
diagnosis finding: raw planner output was not persisted by the S11/S12 harness,
so the baseline extraction incompatibility cannot be reproduced offline. The
pre-registered S13 run must capture raw output before parsing.
"""

from __future__ import annotations

import json
from pathlib import Path

S12 = Path("evidence/week6/s12")
S13 = Path("evidence/week6/s13")


def main() -> int:
    S13.mkdir(parents=True, exist_ok=True)
    records = json.loads((S12 / "records.json").read_text())

    cost_rows = [r for r in records if r["cost_usd"] is not None]
    per_run_total = round(sum(r["cost_usd"] for r in cost_rows), 6)
    recorded_total = json.loads((S12 / "audit.json").read_text())["cost_latency"][
        "aggregate"
    ]["total_cost_usd"]

    raw_output_count = sum(1 for r in records if r.get("raw_output"))

    findings = {
        "phase": "s13_pre_execution_prerequisites",
        "live_calls": 0,
        "parser_diagnosis": {
            "baseline_provenance_runs_inconclusive": 3,
            "raw_output_persisted_in_s12_ledger": raw_output_count,
            "offline_reproduction_possible_from_ledger": raw_output_count > 0,
            "finding": (
                "S11/S12 harness discarded raw planner output; extraction "
                "incompatibility cannot be reproduced offline. S13 must capture "
                "raw output before parsing, per the separation prerequisite."
            ),
        },
        "cost_reconciliation": {
            "per_run_sum_usd": per_run_total,
            "audit_recorded_total_usd": recorded_total,
            "reconciled": abs(per_run_total - recorded_total) < 1e-6,
        },
    }

    (S13 / "prereq.json").write_text(
        json.dumps(findings, indent=2, sort_keys=True) + "\n"
    )
    print(
        "reconciled:",
        findings["cost_reconciliation"]["reconciled"],
        "raw_output_count:",
        raw_output_count,
    )
    return 0 if findings["cost_reconciliation"]["reconciled"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
