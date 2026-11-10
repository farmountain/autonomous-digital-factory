# Testing Rules

## Required discipline

- Follow test-driven development for behaviour changes.
- Write a failing test before implementing a new behaviour.
- Do not delete or weaken an existing assertion to obtain a passing result.
- Do not mock the behaviour the test is meant to verify.
- Prefer deterministic tests; use temporary directories and isolated databases.
- Test negative paths, invalid input and boundary conditions.
- Add a regression test for every fixed defect.

## Verification

After implementation:

1. Run the targeted tests.
2. Run the full suite.
3. Run branch coverage where practical.
4. Record the exact command and exit code.
5. Record skipped tests and explain each skip.

A test result reported by the coding agent is not independent verification: the
ADF verification process must execute the commands separately.
