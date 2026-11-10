"""Week 1 final acceptance — section 13 checklist plus the metrics table.

Runs the real gates (pytest + coverage, ADR checker, adversarial workshop,
PostgreSQL, GitHub Actions, secret scan) and prints a PASS/FAIL table.

Run: .venv/bin/python scripts/week1_acceptance.py
Exits non-zero if any mandatory item fails. PostgreSQL and GitHub checks are
SKIPPED (not failed) when their credentials are absent.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "farmountain/autonomous-digital-factory"
RESULTS: list[tuple[str, str, str]] = []


def record(item: str, ok: bool, detail: str) -> bool:
    RESULTS.append((item, "PASS" if ok else "FAIL", detail))
    return ok


def skip(item: str, detail: str) -> None:
    RESULTS.append((item, "SKIP", detail))


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True)


# --------------------------------------------------------------------- checks


def check_repository() -> bool:
    required = [
        "README.md",
        "pyproject.toml",
        "docs/adr/ADR-001-unified-artifact-model.md",
        "docs/adr/ADR-002-evidence-gated-state-transition.md",
        "src/adf/models/task.py",
        "src/adf/core/state_machine.py",
        "tests",
        ".github/workflows/ci.yml",
    ]
    missing = [path for path in required if not (ROOT / path).exists()]
    git = run("git", "rev-parse", "--is-inside-work-tree")
    ok = not missing and git.returncode == 0
    detail = f"{len(required)} paths, git={'yes' if git.returncode == 0 else 'no'}"
    if missing:
        detail += f", missing={missing}"
    return record("Repository (structure, README, git)", ok, detail)


def check_environment() -> bool:
    import adf

    check = run(sys.executable, "-m", "pip", "check")
    ok = check.returncode == 0
    return record(
        "Python environment (installable, dependencies consistent)",
        ok,
        f"ADF {adf.__version__}, pip check {'clean' if ok else check.stdout.strip()}",
    )


def check_task_model() -> bool:
    from pydantic import ValidationError

    from adf.models.task import Task, TaskStatus

    rejected_title = rejected_extra = rejected_mutation = False
    try:
        Task(title="")
    except ValidationError:
        rejected_title = True
    try:
        Task(title="Build an API", unknown="x")
    except ValidationError:
        rejected_extra = True
    task = Task(title="Build an API")
    try:
        task.status = TaskStatus.ACCEPTED
    except ValidationError:
        rejected_mutation = True
    ok = rejected_title and rejected_extra and rejected_mutation
    return record(
        "Task Model (typed schema, constraints, frozen)",
        ok,
        f"fields={len(Task.model_fields)}, title/extra/mutation guards={ok}",
    )


def check_artifact_model() -> bool:
    from adf.models.artifact import ArtifactKind

    ok = len(ArtifactKind) >= 5
    return record(
        "Artifact Model (>= 5 digital asset kinds)",
        ok,
        f"{len(ArtifactKind)} kinds",
    )


def check_evidence_model() -> bool:
    from uuid import uuid4

    from adf.models.evidence import Evidence, EvidenceResult, EvidenceType

    evidence = Evidence(
        subject_id=uuid4(),
        evidence_type=EvidenceType.UNIT_TEST,
        result=EvidenceResult.PASS,
        executor="pytest",
    )
    ok = evidence.subject_id is not None and evidence.result is EvidenceResult.PASS
    return record(
        "Evidence Model (subject + observed result)",
        ok,
        "subject_id and result bound on a real record",
    )


def check_state_machine() -> bool:
    from adf.core.state_machine import InvalidTransitionError, transition_task
    from adf.models.task import Task, TaskStatus

    task = Task(title="Build an API")
    blocked = accepted = False
    try:
        transition_task(task, TaskStatus.ACCEPTED)
    except InvalidTransitionError:
        blocked = True
    planned = transition_task(task, TaskStatus.PLANNED)
    accepted = planned.status is TaskStatus.PLANNED
    return record(
        "State Machine (illegal transitions rejected)",
        blocked and accepted,
        "CREATED->ACCEPTED blocked, CREATED->PLANNED allowed",
    )


def check_acceptance_gate() -> bool:
    from adf.core.state_machine import MissingEvidenceError, transition_task
    from adf.models.task import Task, TaskStatus

    task = Task(title="Build an API", status=TaskStatus.VERIFYING)
    try:
        transition_task(task, TaskStatus.ACCEPTED, evidence=[])
    except MissingEvidenceError:
        return record(
            "Acceptance Gate (no PASS evidence -> no ACCEPTED)",
            True,
            "MissingEvidenceError raised",
        )
    return record("Acceptance Gate", False, "accepted with no evidence")


def check_failure_handling() -> bool:
    from adf.core.state_machine import MissingFailureReasonError, transition_task
    from adf.models.task import Task, TaskStatus

    task = Task(title="Build an API", status=TaskStatus.EXECUTING)
    try:
        transition_task(task, TaskStatus.FAILED)
    except MissingFailureReasonError:
        with_reason = transition_task(
            task, TaskStatus.FAILED, failure_reason="unit tests failed"
        )
        return record(
            "Failure Handling (FAILED requires a reason)",
            with_reason.status is TaskStatus.FAILED,
            "missing reason blocked, explicit reason accepted",
        )
    return record("Failure Handling", False, "failed without a reason")


def check_postgres() -> bool:
    password = os.environ.get("POSTGRES_PASSWORD")
    if not password:
        skip("PostgreSQL (Docker, live connection)", "POSTGRES_PASSWORD not set")
        return True

    import psycopg

    try:
        with psycopg.connect(
            host="localhost",
            port=5432,
            dbname="adf",
            user="adf",
            password=password,
            connect_timeout=5,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                value = cursor.fetchone()[0]
                cursor.execute("SHOW server_version")
                version = cursor.fetchone()[0]
    except Exception as exc:  # noqa: BLE001 - report, do not crash the report
        return record("PostgreSQL (Docker, live connection)", False, str(exc)[:80])

    return record(
        "PostgreSQL (Docker, live connection)",
        value == 1,
        f"PostgreSQL {version.split()[0]}, SELECT 1 -> (1,)",
    )


def check_ci() -> bool:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        skip("CI (GitHub Actions)", "GITHUB_TOKEN not set")
        return True

    head = run("git", "rev-parse", "HEAD").stdout.strip()
    request = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/actions/runs?per_page=10",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        runs = json.load(response)["workflow_runs"]

    matching = [run_ for run_ in runs if run_["head_sha"] == head]
    if not matching:
        skip("CI (GitHub Actions)", f"no run yet for {head[:7]}")
        return True

    latest = matching[0]
    ok = latest["status"] == "completed" and latest["conclusion"] == "success"
    return record(
        "CI (GitHub Actions: lint, format, tests)",
        ok,
        f"run {latest['id']} {latest['conclusion']} for {head[:7]}",
    )


def check_adrs() -> bool:
    result = run(sys.executable, "scripts/verify_adrs.py")
    ok = result.returncode == 0 and "3/3" in result.stdout
    return record("ADR (>= 2 records, spec template)", ok, "verify_adrs 3/3")


def check_adversarial() -> bool:
    result = run(sys.executable, "scripts/adversarial_workshop.py")
    ok = result.returncode == 0 and "5/5" in result.stdout
    return record("Adversarial Testing (5 experiments)", ok, "workshop 5/5")


def check_secrets() -> bool:
    tracked = run("git", "ls-files").stdout.splitlines()
    offenders: list[str] = []

    patterns = re.compile(
        r"gho_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|ntn_[A-Za-z0-9]{20,}"
    )
    env_path = ROOT / ".env"
    password = ""
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if line.startswith("POSTGRES_PASSWORD="):
                password = line.split("=", 1)[1].strip()

    for name in tracked:
        path = ROOT / name
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        if patterns.search(text):
            offenders.append(f"{name}: token pattern")
        if password and password in text:
            offenders.append(f"{name}: POSTGRES_PASSWORD value")

    ok = not offenders
    detail = "0 secrets in tracked files" if ok else f"found: {offenders}"
    return record("Secrets committed", ok, detail)


def check_coverage() -> tuple[bool, str]:
    report = ROOT / ".coverage-check.json"
    result = run(
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "--cov=adf",
        "--cov-branch",
        f"--cov-report=json:{report}",
    )
    if not report.exists():
        return False, result.stdout[-120:]

    data = json.loads(report.read_text())
    report.unlink(missing_ok=True)

    unit = data["totals"]["percent_covered"]
    covered = data["totals"]["covered_branches"]
    total = data["totals"]["num_branches"]
    branch = (covered / total * 100) if total else 100.0

    ok = unit >= 90 and branch >= 85
    return record(
        "Coverage (>=90% statements, >=85% branches)",
        ok,
        f"statements {unit:.1f}%, branches {branch:.1f}% ({covered}/{total})",
    ), f"{result.stdout.strip().splitlines()[-1]}"


def main() -> int:
    print("Week 1 Acceptance Checklist — section 13\n")

    check_repository()
    check_environment()
    check_task_model()
    check_artifact_model()
    check_evidence_model()
    check_state_machine()
    check_acceptance_gate()
    check_failure_handling()
    check_postgres()
    check_ci()
    check_adrs()
    check_adversarial()
    check_secrets()
    coverage_ok, suite_line = check_coverage()

    width = max(len(item) for item, _s, _d in RESULTS)
    for item, status, detail in RESULTS:
        print(f"{status:<4}  {item:<{width}}  {detail}")

    print(f"\ntest suite: {suite_line}")

    failures = [item for item, status, _d in RESULTS if status == "FAIL"]
    if not coverage_ok:
        failures.append("coverage")

    total = len(RESULTS) + 1
    passed = total - len(failures) - sum(1 for _i, s, _d in RESULTS if s == "SKIP")
    print(
        f"\n{passed}/{total} mandatory items passed"
        f" ({sum(1 for _i, s, _d in RESULTS if s == 'SKIP')} skipped)"
    )

    if failures:
        print("\nFAILURES")
        for item in failures:
            print(" -", item)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
