"""Three incident tabletop exercises (Week 5 Day 6 evidence).

Each exercise produces an incident record, a containment report and a postmortem
in evidence/week5/incidents/, and appends audit events to a chain.
"""

from __future__ import annotations

import json
from pathlib import Path

from adf.audit.event_store import AuditStore
from adf.incident.response import (
    Containment,
    ContainmentAction,
    Incident,
    Postmortem,
)

OUTPUT = Path("evidence/week5/incidents")


def exercise(
    name: str,
    signal: str,
    summary: str,
    actions: tuple[str, ...],
    root_cause: str,
    corrective: tuple[str, ...],
    affected_tenants: tuple[str, ...],
    affected_workflows: tuple[str, ...],
) -> dict:
    audit = AuditStore(OUTPUT / f"{name}.audit.jsonl")
    incident = Incident(f"INC-{name.upper()}", signal, summary, "tabletop")
    audit.append(
        "incident.opened",
        incident=incident.incident_id,
        severity=incident.severity.value,
    )

    containment = Containment()
    for step in actions:
        containment.apply(ContainmentAction(step, authorized_by="oncall-lead"))
        audit.append(
            "credential.revoked" if "revoke" in step.lower() else "incident.contained",
            step=step,
            incident=incident.incident_id,
        )

    postmortem = Postmortem(
        incident_id=incident.incident_id,
        severity=incident.severity.value,
        timeline=("detected", "contained", "evidence preserved", "recovery started"),
        root_cause=root_cause,
        contributing_factors=("tabletop scenario",),
        affected_tenants=affected_tenants,
        affected_workflows=affected_workflows,
        corrective_actions=corrective,
        owner="platform",
    )

    record = {
        "incident": asdict_incident(incident, summary),
        "containment": containment.report(),
        "postmortem": {
            "incident_id": postmortem.incident_id,
            "severity": postmortem.severity,
            "root_cause": postmortem.root_cause,
            "corrective_actions": list(postmortem.corrective_actions),
            "owner": postmortem.owner,
            "validation": postmortem.validate(),
        },
        "audit_verified": audit.verify() == [],
        "audit_events": [record.payload["action"] for record in audit.load()],
    }
    (OUTPUT / f"{name}.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n"
    )
    return record


def asdict_incident(incident: Incident, summary: str) -> dict:
    return {
        "id": incident.incident_id,
        "signal": incident.signal,
        "severity": incident.severity.value,
        "summary": summary,
    }


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)

    records = [
        exercise(
            "secret-leak",
            "secret_leak",
            "Tool output contained a credential-like string; scan blocked the write.",
            ("revoke api-token-7", "isolate worker-3"),
            "secret captured in a debug log before redaction was applied",
            ("add scanner pattern to the pre-write path", "rotate credential"),
            ("acme",),
            ("R-100",),
        ),
        exercise(
            "deployment-failure",
            "widespread_workflow_failure",
            "Canary halted at 10% after error rate exceeded policy.",
            ("halt rollout", "restore previous artifact digest"),
            "incompatible schema change shipped with the candidate",
            ("require schema compatibility gate",),
            ("acme", "globex"),
            ("R-101", "R-102"),
        ),
        exercise(
            "infinite-loop",
            "repeated_replanning",
            "Planner repeated the same invalid plan until the cap stopped the run.",
            ("cancel run", "block scope"),
            "validation feedback was identical each attempt and the model repeated it",
            ("detect repeated plan digest and escalate early",),
            ("acme",),
            ("R-103",),
        ),
    ]

    for record in records:
        print(
            record["incident"]["id"],
            record["postmortem"]["validation"]["complete"],
            record["audit_verified"],
            record["containment"]["evidence_preserved"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
