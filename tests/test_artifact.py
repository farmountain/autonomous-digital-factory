import uuid

import pytest
from pydantic import ValidationError

from adf.models.artifact import Artifact, ArtifactKind


def test_create_artifact():

    artifact = Artifact(
        name="Expense Management API",
        kind=ArtifactKind.API,
        version="0.1.0",
    )

    assert artifact.kind == ArtifactKind.API
    assert artifact.version == "0.1.0"
    assert artifact.specification == {}
    assert artifact.dependency_ids == ()


@pytest.mark.parametrize(
    "version",
    ["1.0", "v1.0.0", "1.0.0.0", "1.0.0-rc1", "", "latest"],
)
def test_artifact_rejects_invalid_semver(version):

    with pytest.raises(ValidationError):
        Artifact(
            name="Expense Management API",
            kind=ArtifactKind.API,
            version=version,
        )


@pytest.mark.parametrize(
    "version",
    ["0.0.1", "1.2.3", "10.20.30"],
)
def test_artifact_accepts_semver(version):

    artifact = Artifact(
        name="Expense Management API",
        kind=ArtifactKind.API,
        version=version,
    )

    assert artifact.version == version


def test_artifact_requires_name():

    with pytest.raises(ValidationError):
        Artifact(
            name="x",
            kind=ArtifactKind.API,
            version="0.1.0",
        )


def test_artifact_requires_kind():

    with pytest.raises(ValidationError):
        Artifact(
            name="Expense Management API",
            version="0.1.0",
        )


def test_artifact_is_immutable():

    artifact = Artifact(
        name="Expense Management API",
        kind=ArtifactKind.API,
        version="0.1.0",
    )

    with pytest.raises(ValidationError):
        artifact.version = "9.9.9"


def test_artifact_rejects_unknown_fields():

    with pytest.raises(ValidationError):
        Artifact(
            name="Expense Management API",
            kind=ArtifactKind.API,
            version="0.1.0",
            owner="someone",
        )


def test_artifact_supports_required_kinds():

    assert {
        ArtifactKind.APPLICATION,
        ArtifactKind.API,
        ArtifactKind.AGENT,
        ArtifactKind.MCP_SERVER,
        ArtifactKind.DATASET,
        ArtifactKind.INFRASTRUCTURE,
    } <= set(ArtifactKind)

    assert len(ArtifactKind) >= 5


def test_specification_default_is_not_shared():

    first = Artifact(name="API one", kind=ArtifactKind.API, version="0.1.0")
    second = Artifact(name="API two", kind=ArtifactKind.API, version="0.1.0")

    assert first.specification is not second.specification


def test_artifact_tracks_dependencies():

    database = Artifact(
        name="Expense Database",
        kind=ArtifactKind.DATASET,
        version="0.1.0",
    )

    api = Artifact(
        name="Expense Management API",
        kind=ArtifactKind.API,
        version="0.1.0",
        dependency_ids=(database.id,),
    )

    assert api.dependency_ids == (database.id,)
    assert isinstance(database.id, uuid.UUID)


def test_behavior_contracts_live_in_specification():
    """Pins ADR-001's claim: Week 1 has no behavior field (B in A=(I,K,S,D,B,V,E))."""

    artifact = Artifact(
        name="Expense Management API",
        kind=ArtifactKind.API,
        version="0.1.0",
        specification={"behavior": {"operations": ["create_expense"]}},
    )

    assert "behavior" not in Artifact.model_fields
    assert artifact.specification["behavior"] == {"operations": ["create_expense"]}
