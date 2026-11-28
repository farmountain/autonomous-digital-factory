"""ADF 12-week plan gate runner.

Reads docs/planning/adf-12-week-plan.yaml and executes each session's
acceptance commands. Writes one evidence record per session, an aggregate
status file, and a standing reminder list for every gate that is not PASS.

A session is PASS only when every acceptance command exits 0 and the evidence
record was written by this runner. Missing session test files are
NOT_IMPLEMENTED (an open gate), not a failure. A command that runs and exits
non-zero is FAIL.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "docs" / "planning" / "adf-12-week-plan.yaml"
EVIDENCE_DIR = REPO / "evidence" / "plan" / "sessions"
STATUS_FILE = REPO / "evidence" / "plan" / "status.json"
REMINDERS = REPO / "docs" / "planning" / "OPEN-GATE-REMINDERS.md"

STATUSES = {"PASS", "FAIL", "NOT_IMPLEMENTED"}


def load_manifest(path: Path = MANIFEST) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def run_command(
    command: str, *, cwd: Path = REPO, timeout: int = 600
) -> tuple[int, str]:
    completed = subprocess.run(
        command,
        shell=True,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    return completed.returncode, output


def resolve_command(command: str) -> str:
    """Run tools with the same interpreter as this runner (project venv)."""
    if command.startswith("pytest "):
        return f'"{sys.executable}" -m pytest ' + command[len("pytest ") :]
    if command.startswith("ruff "):
        return f'"{sys.executable}" -m ruff ' + command[len("ruff ") :]
    return command


def run_session(session: dict, *, cwd: Path = REPO) -> dict:
    test_file = cwd / session["test_file"]
    started = datetime.now(UTC).isoformat()
    if not test_file.is_file():
        return {
            "session_id": session["id"],
            "status": "NOT_IMPLEMENTED",
            "reason": f"session test file missing: {session['test_file']}",
            "started_at": started,
            "acceptance": [],
        }

    results = []
    for ac in session["acceptance"]:
        executed = resolve_command(ac["verify"])
        rc, output = run_command(executed, cwd=cwd)
        match = re.search(r"(\d+) skipped", output)
        skipped = int(match.group(1)) if match else 0
        results.append(
            {
                "id": ac["id"],
                "statement": ac["statement"],
                "command": ac["verify"],
                "executed": executed,
                "exit_code": rc,
                "skipped": skipped,
                "output_digest": _digest(output),
                "output_tail": output[-2000:],
                "passed": rc == 0 and skipped == 0,
            }
        )

    failed = [r for r in results if not r["passed"]]
    return {
        "session_id": session["id"],
        "status": "FAIL" if failed else "PASS",
        "reason": (
            "; ".join(
                f"{r['id']} exit={r['exit_code']} skipped={r['skipped']}"
                for r in failed
            )
            if failed
            else ""
        ),
        "started_at": started,
        "completed_at": datetime.now(UTC).isoformat(),
        "acceptance": results,
    }


def write_evidence(record: dict, *, evidence_dir: Path = EVIDENCE_DIR) -> Path:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    path = evidence_dir / f"{record['session_id']}.json"
    path.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return path


def summarise(
    manifest: dict,
    records: list[dict],
    *,
    status_file: Path = STATUS_FILE,
    reminders: Path = REMINDERS,
) -> dict:
    by_id = {r["session_id"]: r for r in records}
    rows = []
    for session in manifest["sessions"]:
        record = by_id.get(session["id"])
        rows.append(
            {
                "id": session["id"],
                "week": session["week"],
                "title": session["title"],
                "gates": session["gates"],
                "status": record["status"] if record else "NOT_RUN",
                "reason": record.get("reason", "") if record else "",
            }
        )

    counts = {status: 0 for status in ("PASS", "FAIL", "NOT_IMPLEMENTED", "NOT_RUN")}
    for row in rows:
        counts[row["status"]] += 1

    status = {
        "generated_at": datetime.now(UTC).isoformat(),
        "counts": counts,
        "sessions": rows,
    }
    status_file.parent.mkdir(parents=True, exist_ok=True)
    status_file.write_text(
        json.dumps(status, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    open_rows = [row for row in rows if row["status"] != "PASS"]
    lines = [
        "# ADF 12-week plan — open gate reminders",
        "",
        f"Generated: {status['generated_at']}",
        (
            f"PASS {counts['PASS']} / FAIL {counts['FAIL']} / "
            f"NOT_IMPLEMENTED {counts['NOT_IMPLEMENTED']} / NOT_RUN {counts['NOT_RUN']}"
        ),
        "",
        "A session is PASS only when every acceptance command exits 0. These gates",
        "stay open until then; they do not stop later sessions from running.",
        "",
    ]
    for row in open_rows:
        lines.append(f"- [ ] {row['id']} — {row['title']} — {row['status']}")
        if row["reason"]:
            lines.append(f"      reason: {row['reason']}")
        lines.append(f"      gates: {', '.join(row['gates'])}")
    if not open_rows:
        lines.append("- none: all sessions PASS")
    lines.append("")
    reminders.write_text("\n".join(lines), encoding="utf-8")
    return status


def check_evidence(session_id: str, *, evidence_dir: Path = EVIDENCE_DIR) -> int:
    path = evidence_dir / f"{session_id}.json"
    if not path.is_file():
        print(f"MISSING {path}")
        return 1
    record = json.loads(path.read_text(encoding="utf-8"))
    if record.get("status") != "PASS":
        print(f"NOT PASS {session_id}: {record.get('status')}")
        return 1
    if not record.get("acceptance") or not all(
        ac.get("passed") for ac in record["acceptance"]
    ):
        print(f"ACCEPTANCE NOT GREEN {session_id}")
        return 1
    print(f"OK {session_id}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--session", help="run one session id, e.g. W6-D1")
    target.add_argument("--all", action="store_true", help="run every session")
    target.add_argument("--check-evidence", metavar="ID", help="verify a record")
    parser.add_argument(
        "--fail-on-fail",
        action="store_true",
        help="exit non-zero when a session FAILs (default: report only)",
    )
    args = parser.parse_args(argv)

    if args.check_evidence:
        return check_evidence(args.check_evidence)

    manifest = load_manifest()
    by_id = {session["id"]: session for session in manifest["sessions"]}
    if args.session:
        if args.session not in by_id:
            print(f"unknown session {args.session}", file=sys.stderr)
            return 2
        selected = [by_id[args.session]]
    else:
        selected = manifest["sessions"]

    records = []
    for session in selected:
        record = run_session(session)
        write_evidence(record)
        records.append(record)
        line = f"{session['id']}: {record['status']} {record.get('reason', '')}"
        print(line.rstrip())

    status = summarise(manifest, records)
    print(json.dumps(status["counts"], sort_keys=True))
    if args.fail_on_fail and status["counts"]["FAIL"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
