"""Spec-conformance check for Week 1 section 5 ("ADF Core data models").

Every expectation below is transcribed from the Week 1 lab text, not from the
implementation. Run with:

    .venv/bin/python scripts/verify_models.py

Exits non-zero if any clause drifts from the spec.
"""

import sys
import tomllib
from pathlib import Path
from typing import Any

from adf.models.artifact import Artifact, ArtifactKind
from adf.models.evidence import Evidence, EvidenceResult, EvidenceType
from adf.models.task import Task, TaskPriority, TaskStatus

failures: list[str] = []
checks = 0


def check(label: str, fn: Any) -> None:
    global checks
    checks += 1
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 - a failed clause is a data point
        failures.append(f"{label}: {type(exc).__name__}: {exc}")
        print(f"FAIL  {label}  ({type(exc).__name__}: {exc})")
    else:
        print(f"ok    {label}")


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def raises(exc_type: type[BaseException], fn: Any) -> None:
    try:
        fn()
    except exc_type:
        return
    raise AssertionError(f"expected {exc_type.__name__}")


def annotation_of(model: Any, name: str) -> str:
    ann = model.model_fields[name].annotation
    text = ann.__name__ if isinstance(ann, type) else str(ann)
    # typing renders uuid.UUID with its module qualifier; the spec writes UUID.
    return text.replace("uuid.UUID", "UUID")


def field_names(model: Any) -> list[str]:
    return list(model.model_fields)


def default_of(model: Any, name: str) -> Any:
    field = model.model_fields[name]
    if field.default_factory is not None:
        return "factory"
    return field.default


# ---------------------------------------------------------------- 5.1 pyproject


def check_pyproject() -> None:
    data = tomllib.loads(Path("pyproject.toml").read_text())

    expect(data["build-system"]["build-backend"] == "setuptools.build_meta", "backend")
    expect(
        "setuptools>=69" in data["build-system"]["requires"],
        "setuptools>=69 missing",
    )
    project = data["project"]
    expect(project["requires-python"] == ">=3.12", "requires-python")
    deps = project["dependencies"]
    expect("pydantic>=2.7,<3" in deps, "pydantic bound")
    expect("psycopg[binary]>=3.2,<4" in deps, "psycopg bound")
    dev = project["optional-dependencies"]["dev"]
    expect("pytest>=8,<10" in dev, "pytest bound")
    expect("pytest-cov>=5,<8" in dev, "pytest-cov bound")
    expect("ruff>=0.9" in dev, "ruff bound")
    expect(data["tool"]["setuptools"]["packages"]["find"]["where"] == ["src"], "src")
    expect(data["tool"]["pytest"]["ini_options"]["pythonpath"] == ["src"], "pythonpath")
    expect(data["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests"], "tests")
    expect(data["tool"]["ruff"]["line-length"] == 88, "line-length")
    expect(data["tool"]["ruff"]["target-version"] == "py312", "target-version")
    expect(
        data["tool"]["ruff"]["lint"]["select"] == ["E", "F", "I", "B", "UP"], "select"
    )
    expect(data["tool"]["coverage"]["run"]["source"] == ["adf"], "coverage source")
    expect(data["tool"]["coverage"]["run"]["branch"] is True, "branch coverage")
    expect(data["tool"]["coverage"]["report"]["fail_under"] == 90, "fail_under")


# --------------------------------------------------------------- 5.2 Task model


def check_task() -> None:
    config = Task.model_config
    expect(config.get("frozen") is True, "Task must be frozen")
    expect(config.get("extra") == "forbid", "Task must forbid extra fields")

    expect(
        field_names(Task)
        == [
            "id",
            "title",
            "description",
            "status",
            "priority",
            "acceptance_criteria",
            "dependency_ids",
            "created_at",
            "updated_at",
        ],
        f"field order/set: {field_names(Task)}",
    )
    expect(annotation_of(Task, "id") == "UUID", "id: UUID")
    expect(annotation_of(Task, "title") == "str", "title: str")
    expect(annotation_of(Task, "description") == "str", "description: str")
    expect(annotation_of(Task, "status") == "TaskStatus", "status: TaskStatus")
    expect(annotation_of(Task, "priority") == "TaskPriority", "priority: TaskPriority")
    expect(
        annotation_of(Task, "acceptance_criteria") == "tuple[str, ...]",
        "acceptance_criteria: tuple[str, ...]",
    )
    expect(
        annotation_of(Task, "dependency_ids") == "tuple[UUID, ...]",
        "dependency_ids: tuple[UUID, ...]",
    )
    expect(annotation_of(Task, "created_at") == "datetime", "created_at: datetime")
    expect(annotation_of(Task, "updated_at") == "datetime", "updated_at: datetime")

    expect(default_of(Task, "id") == "factory", "id default_factory")
    expect(default_of(Task, "description") == "", 'description default ""')
    expect(default_of(Task, "status") is TaskStatus.CREATED, "status default CREATED")
    expect(default_of(Task, "priority") is TaskPriority.MEDIUM, "priority MEDIUM")
    expect(default_of(Task, "acceptance_criteria") == (), "acceptance_criteria ()")
    expect(default_of(Task, "dependency_ids") == (), "dependency_ids ()")
    expect(default_of(Task, "created_at") == "factory", "created_at factory")
    expect(default_of(Task, "updated_at") == "factory", "updated_at factory")

    raises(Exception, lambda: Task(title=""))
    raises(Exception, lambda: Task(title="x" * 201))
    raises(Exception, lambda: Task(title="spec check", description="x" * 5001))
    raises(Exception, lambda: Task(title="spec check", status="NOT_A_STATUS"))
    raises(Exception, lambda: Task(title="spec check", unexpected="v"))

    task = Task(title="spec check")
    expect(task.created_at.utcoffset() is not None, "created_at must be tz-aware")
    expect(task.created_at.utcoffset().total_seconds() == 0, "created_at must be UTC")

    expect(len(TaskStatus) == 8, "TaskStatus must have 8 members")
    expect(
        {m.value for m in TaskStatus}
        == {
            "CREATED",
            "PLANNED",
            "READY",
            "EXECUTING",
            "VERIFYING",
            "ACCEPTED",
            "FAILED",
            "CANCELLED",
        },
        "TaskStatus values",
    )
    expect(
        {m.value for m in TaskPriority} == {"LOW", "MEDIUM", "HIGH", "CRITICAL"},
        "TaskPriority values",
    )


# ----------------------------------------------------------- 5.3 Artifact model


def check_artifact() -> None:
    config = Artifact.model_config
    expect(config.get("frozen") is True, "Artifact must be frozen")
    expect(config.get("extra") == "forbid", "Artifact must forbid extra fields")

    expect(
        field_names(Artifact)
        == [
            "id",
            "name",
            "kind",
            "version",
            "specification",
            "dependency_ids",
            "created_at",
        ],
        f"field order/set: {field_names(Artifact)}",
    )
    expect(annotation_of(Artifact, "name") == "str", "name: str")
    expect(annotation_of(Artifact, "kind") == "ArtifactKind", "kind: ArtifactKind")
    expect(annotation_of(Artifact, "version") == "str", "version: str")
    expect(
        annotation_of(Artifact, "specification") == "dict[str, object]",
        "specification: dict[str, object]",
    )
    expect(
        annotation_of(Artifact, "dependency_ids") == "tuple[UUID, ...]",
        "dependency_ids: tuple[UUID, ...]",
    )
    expect(default_of(Artifact, "specification") == "factory", "specification factory")
    expect(default_of(Artifact, "dependency_ids") == (), "dependency_ids ()")

    expect(
        {m.value for m in ArtifactKind}
        == {
            "APPLICATION",
            "API",
            "AGENT",
            "MCP_SERVER",
            "DATASET",
            "MODEL",
            "DOCUMENT",
            "INFRASTRUCTURE",
            "WORKFLOW",
        },
        "ArtifactKind values",
    )
    expect(len(ArtifactKind) == 9, "ArtifactKind must have 9 members")

    raises(
        Exception, lambda: Artifact(name="x", kind=ArtifactKind.API, version="0.1.0")
    )
    for bad in ("1.0", "v1.0.0", "1.0.0.0", "1.0.0-rc1", "latest"):
        raises(
            Exception,
            lambda v=bad: Artifact(name="API", kind=ArtifactKind.API, version=v),
        )
    good = Artifact(name="API", kind=ArtifactKind.API, version="0.1.0")
    expect(good.version == "0.1.0", "semver accepted")
    raises(
        Exception,
        lambda: Artifact(name="API", kind=ArtifactKind.API, version="0.1.0", x=1),
    )


# ----------------------------------------------------------- 5.4 Evidence model


def check_evidence() -> None:
    config = Evidence.model_config
    expect(config.get("frozen") is True, "Evidence must be frozen")
    expect(config.get("extra") == "forbid", "Evidence must forbid extra fields")

    expect(
        field_names(Evidence)
        == [
            "id",
            "subject_id",
            "evidence_type",
            "result",
            "executor",
            "report_uri",
            "integrity_hash",
            "observed_at",
        ],
        f"field order/set: {field_names(Evidence)}",
    )
    expect(annotation_of(Evidence, "subject_id") == "UUID", "subject_id: UUID")
    expect(
        annotation_of(Evidence, "evidence_type") == "EvidenceType",
        "evidence_type: EvidenceType",
    )
    expect(annotation_of(Evidence, "result") == "EvidenceResult", "result: enum")
    expect(annotation_of(Evidence, "executor") == "str", "executor: str")
    expect(annotation_of(Evidence, "report_uri") == "str | None", "report_uri optional")
    expect(
        annotation_of(Evidence, "integrity_hash") == "str | None",
        "integrity_hash optional",
    )
    expect(default_of(Evidence, "report_uri") is None, "report_uri default None")
    expect(default_of(Evidence, "integrity_hash") is None, "integrity_hash None")

    expect(
        {m.value for m in EvidenceType}
        == {
            "UNIT_TEST",
            "INTEGRATION_TEST",
            "STATIC_ANALYSIS",
            "SECURITY_SCAN",
            "MANUAL_REVIEW",
            "BUILD_RESULT",
        },
        "EvidenceType values",
    )
    expect(
        {m.value for m in EvidenceResult} == {"PASS", "FAIL", "ERROR"},
        "EvidenceResult values",
    )

    import uuid

    raises(
        Exception,
        lambda: Evidence(
            evidence_type=EvidenceType.UNIT_TEST,
            result=EvidenceResult.PASS,
            executor="pytest",
        ),
    )
    raises(
        Exception,
        lambda: Evidence(
            subject_id=uuid.uuid4(),
            evidence_type=EvidenceType.UNIT_TEST,
            result=EvidenceResult.PASS,
            executor="",
        ),
    )
    evidence = Evidence(
        subject_id=uuid.uuid4(),
        evidence_type=EvidenceType.UNIT_TEST,
        result=EvidenceResult.PASS,
        executor="pytest",
    )
    expect(evidence.integrity_hash is None, "hash optional by default")
    expect(evidence.observed_at.utcoffset() is not None, "observed_at tz-aware")


def main() -> int:
    print("Week 1 section 5 conformance — ADF Core data models\n")

    print("5.1 pyproject.toml")
    check("build-system / project / tool configuration matches spec", check_pyproject)
    print("\n5.2 Task model")
    check("Task config, fields, defaults, constraints, enums", check_task)
    print("\n5.3 Artifact model")
    check("Artifact config, fields, SemVer, 9 kinds", check_artifact)
    print("\n5.4 Evidence model")
    check("Evidence config, fields, enums, constraints", check_evidence)

    print(f"\n{checks - len(failures)}/{checks} clauses conform")
    if failures:
        print("\nFAILURES")
        for item in failures:
            print(" -", item)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
