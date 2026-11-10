---
name: verify-release
description: Decide whether a change is releasable. Use before marking a task ACCEPTED or producing a release.
---

# Release Verification

## Required checks

- Full test suite with exit code.
- Static analysis (ruff check) with exit code.
- Format check (ruff format --check) with exit code.
- Acceptance criteria mapped to evidence records.
- No secrets or credentials in the diff.
- Evidence digest present and matching the stored file.

## Rules

- A missing check is a failed check; do not assume.
- A skipped test must be explained, not ignored.
- Verification is executed by the verifier, not reported by the implementer.
- Any FAILED evidence blocks release regardless of other results.

## Output

Gate-by-gate table (check, command, exit code, evidence id) and a decision.

## Decision

- RELEASE: every required check passed and every acceptance criterion has
  evidence.
- BLOCK: anything else, with the blocking evidence named.
