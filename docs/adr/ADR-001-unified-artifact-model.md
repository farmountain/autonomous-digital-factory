# ADR-001: Unified Digital Artifact Model

## Status

Accepted

## Context

ADF must manage more than source code.

It must manage applications, APIs, agents, MCP servers, datasets, workflows,
infrastructure and documentation.

## Decision

Introduce a unified Artifact abstraction.

Each Artifact must have:

- Unique identity
- Kind
- Specification
- Dependencies
- Version
- Evidence references

## Alternatives

1. Model every asset as a file.
2. Build separate models for every asset type.
3. Introduce a unified Artifact model.

## Rationale

A unified model provides common lifecycle management, traceability and
verification interfaces.

Type-specific behavior can be added through specialized schemas later.

## Consequences

Positive:

- Common artifact lifecycle.
- Easier dependency tracking.
- Easier verification integration.

Negative:

- Some asset-specific fields require specialized models.
- Generic metadata requires stricter schema governance.

## Validation

The model must represent at least:

- Application
- API
- Agent
- MCP Server
- Dataset
- Infrastructure

## Week 1 implementation notes

`adf.models.artifact.Artifact` implements this decision as a frozen Pydantic
model with `extra="forbid"`, a SemVer-shaped `version` (`^\d+\.\d+\.\d+$`) and
`ArtifactKind` covering all nine kinds above. The assertions live in
`tests/test_artifact.py::test_artifact_supports_required_kinds`,
`tests/test_artifact.py::test_artifact_rejects_invalid_semver` and
`tests/test_artifact.py::test_specification_default_is_not_shared`.

Artifact-to-Evidence linkage is deliberately *not* implemented yet: the
Evidence model points at a subject id, and a dedicated evidence graph arrives
with the verification engine.
