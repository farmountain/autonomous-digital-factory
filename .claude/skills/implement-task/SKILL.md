---
name: implement-task
description: Implement one approved ADF task end to end. Use when a task carries requirements, acceptance criteria and constraints.
---

# Implement Task

## Inputs

- Task ID, objective, acceptance criteria and constraints.
- The relevant code slice (no whole-repository dump).
- The verification commands that will be run independently afterwards.

## Procedure

1. Inspect the repository: `git status`, `git log -5 --oneline`, relevant files.
2. State the design, affected files and failure conditions before writing code.
3. Apply the `tdd` skill for every behaviour change.
4. Keep the diff minimal; do not touch unrelated files.
5. Run targeted tests, then the full suite plus lint and format.
6. Inspect the complete `git diff`.
7. Report commands and their real exit codes.

## Restrictions

- Do not modify tests to make them pass.
- Do not weaken acceptance criteria.
- Do not access the network, production systems or secrets.
- Do not claim success without executed evidence.

## Output

Task ID, changed files, acceptance-criteria mapping, commands executed with
results, remaining risks and known limitations.
