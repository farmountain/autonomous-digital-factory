"""Apply the Week 5 review corrections to the assessment, versioned.

The original assessment.json is preserved untouched. This script derives
assessment-v2.json from it, changes only the gate classifications the review
required, and records the hash it supersedes so the change is auditable.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path("docs/production-readiness")
SOURCE = ROOT / "assessment.json"
TARGET = ROOT / "assessment-v2.json"

# Gate -> (status, scope note, what remains unproven)
CORRECTIONS = {
    "G2": {
        "status": "PASS",
        "qualification": "instrumentation and propagation tested in-process; no OTLP exporter or Collector pipeline",  # noqa: E501
    },
    "G6": {
        "status": "NOT TESTED",
        "qualification": "application-level tenant enforcement PASS within tested scope",  # noqa: E501
        "unproven": [
            "PostgreSQL RLS executed live (SQL contract only)",
            "LangGraph checkpoint tenant isolation",
            "memory/vector retrieval isolation",
        ],
    },
    "G10": {
        "status": "PASS",
        "qualification": "release-policy evaluation tested; no deployed release operation",  # noqa: E501
    },
    "G11": {
        "status": "NOT TESTED",
        "qualification": "release policy PASS; rollback is a plan check, never executed",  # noqa: E501
        "unproven": [
            "actual deployment rollback",
            "staging canary deployment",
            "schema compatibility against a live database",
        ],
    },
}

CARRY_FORWARD = [
    {
        "id": "CF-01",
        "priority": 1,
        "item": "PostgreSQL RLS and checkpoint tenant isolation",
        "acceptance": "RLS tests executed against a live server incl. FORCE ROW LEVEL SECURITY; checkpoint store scoped by tenant; cross-tenant read denied through a real adapter",  # noqa: E501
    },
    {
        "id": "CF-02",
        "priority": 2,
        "item": "SBOM, artifact provenance and a real staging canary + rollback",
        "acceptance": "SBOM generated and attached; digest verified against the tested artifact; canary halted on injected failure; rollback executed and verified",  # noqa: E501
    },
    {
        "id": "CF-03",
        "priority": 3,
        "item": "OTLP exporter and Collector pipeline",
        "acceptance": "spans exported to a running collector; cross-process propagation observed; alerts evaluated against generated failures",  # noqa: E501
    },
    {
        "id": "CF-04",
        "priority": 4,
        "item": "Durable usage-event ledger",
        "acceptance": "usage events idempotent; attributed to tenant/workflow/task/agent/provider; estimated cost distinguished from reconciled billing",  # noqa: E501
    },
    {
        "id": "CF-05",
        "priority": 5,
        "item": "External audit trust anchor",
        "acceptance": "independent signing/checkpoint authority; protected checkpoints; whole-chain rewrite detected",  # noqa: E501
    },
]


def main() -> int:
    original_text = SOURCE.read_text()
    original = json.loads(original_text)
    corrected = json.loads(original_text)

    for gate, correction in CORRECTIONS.items():
        entry = corrected["gates"][gate]
        entry["status"] = correction["status"]
        entry["qualification"] = correction["qualification"]
        if "unproven" in correction:
            entry["unproven"] = correction["unproven"]
        entry["review_corrected"] = True

    corrected["supersedes"] = {
        "file": str(SOURCE),
        "sha256": hashlib.sha256(original_text.encode("utf-8")).hexdigest(),
    }
    corrected["review_note"] = (
        "Gate classifications corrected after the Week 5 review: G6 and G11 are "
        "NOT TESTED overall; G2 and G10 are PASS for their tested scope only. "
        "Fault results are unchanged."
    )
    corrected["carry_forward"] = CARRY_FORWARD
    corrected["production_approval"] = original["production_approval"]
    corrected["engineering_milestone_accepted"] = True
    corrected["acceptance_basis"] = (
        "Milestone accepted with exceptions: G6 and G11 are NOT TESTED overall "
        "and carried as CF-01 and CF-02; production approval remains false."
    )

    TARGET.write_text(json.dumps(corrected, indent=2, sort_keys=True) + "\n")
    print("wrote", TARGET)
    print(
        "gates:", {gate: entry["status"] for gate, entry in corrected["gates"].items()}
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
