# Architecture Decision Records — ADF

Identifiers in this repository are namespaced **ADF-ADR-NNN**.

The AAO implementation repository keeps its own, unrelated decisions under
**AAO-ADR-NNN**. The two sets overlap in numbering by coincidence; always use
the repo prefix when citing one.

| ID | Title | Status |
|---|---|---|
| ADF-ADR-001 | [Unified Digital Artifact Model](ADR-001-unified-artifact-model.md) | Accepted |
| ADF-ADR-002 | [Evidence-Gated State Transition](ADR-002-evidence-gated-state-transition.md) | Accepted |

Both documents are checked by `scripts/verify_adrs.py` (run inside the test
suite), which enforces section 10's required structure and cross-references.
