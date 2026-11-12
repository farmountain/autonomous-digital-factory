"""Seed the Evidence Registry from genuine committed evidence only.

Inserts S8 live runs (live_experimental), Week 5 capstone fault records
(synthetic — evaluator/fault testing only), and Week 4/5 live trace runs
(historical). No row is manufactured; every row names a source path and its sha256.
The coverage report is written as evidence; it is expected to show 1 category with
live/historical execution evidence and generalization not supported.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from adf.evaluation.evidence_registry import (
    EvidenceClass,
    EvidenceRecord,
    EvidenceRegistry,
)

OUT = Path("evidence/week6/s10")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def from_s8(records: list[dict], raw_path: Path) -> list[EvidenceRecord]:
    rows = []
    for r in records:
        rows.append(
            EvidenceRecord(
                record_id=r["run_id"],
                evidence_class=EvidenceClass.LIVE_EXPERIMENTAL,
                task_id=f"task-{r['run_index']}",
                category="dependency_resolution_dag_planning",
                spec_id="expense_management",
                planner_raw=f"deepseek-flash:{r['arm']}",
                experiment_id="week6_s8",
                arm=r["arm"],
                harness_version="week6_s8",
                outcome="VALID" if r["valid"] else "INVALID",
                cost_usd=r["cost_usd"],
                failures=r["issue_codes"],
                interventions=0,
                source_path=str(raw_path),
                source_sha256=sha256_file(raw_path),
            )
        )
    return rows


def from_fault_record(path: Path) -> EvidenceRecord:
    record = json.loads(path.read_text())
    return EvidenceRecord(
        record_id=record["id"],
        evidence_class=EvidenceClass.SYNTHETIC,
        task_id=record["id"],
        category="fault_injection",
        spec_id="week5_capstone",
        planner_raw="n/a",
        harness_version="week5_capstone",
        outcome="VALID" if record["verdict"] == "PASS" else "INVALID",
        cost_usd=None,
        failures=(record["scenario"],),
        interventions=0,
        source_path=str(path),
        source_sha256=sha256_file(path),
    )


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    Path("evidence/week6/s10/registry.db").unlink(
        missing_ok=True
    )  # reproducible rebuild
    registry = EvidenceRegistry(OUT / "registry.db")

    s8_records = json.loads(Path("evidence/week6/s8/records.json").read_text())
    for record in from_s8(s8_records, Path("evidence/week6/s8/records.json")):
        registry.add(record)

    for index in range(1, 13):
        path = Path(f"evidence/week5/capstone/F{index:02d}.json")
        registry.add(from_fault_record(path))

    historical = ("live-valid", "live-repair")
    for name in historical:
        trace = json.loads(
            Path(f"evidence/week4/v6/runs/{name}/trace.json").read_text()
        )
        registry.add(
            EvidenceRecord(
                record_id=trace.get("run_id", name),
                evidence_class=EvidenceClass.HISTORICAL,
                task_id=name,
                category="dependency_resolution_dag_planning",
                spec_id="expense_management",
                planner_raw="deepseek-flash:live",
                harness_version="week4_v6",
                outcome=(
                    "VALID"
                    if trace.get("verification", {}).get("ok") is True
                    else "INCONCLUSIVE"
                ),
                cost_usd=None,
                failures=(),
                interventions=0,
                source_path=f"evidence/week4/v6/runs/{name}/trace.json",
                source_sha256=sha256_file(
                    Path(f"evidence/week4/v6/runs/{name}/trace.json")
                ),
            )
        )

    coverage = registry.coverage()
    (OUT / "coverage.json").write_text(
        json.dumps(coverage, indent=2, sort_keys=True) + "\n"
    )

    print("records:", coverage["records_total"])
    print("per_class:", coverage["per_class"])
    print(
        "categories with live/historical evidence:",
        coverage["categories_with_live_or_historical_evidence"],
    )
    print("generalization supported:", coverage["generalization_supported"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
