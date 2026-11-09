# Autonomous Digital Factory

## Project Purpose

Build an evidence-driven autonomous digital factory.

## Engineering Principles

1. First principles before implementation.
2. Strong typing and explicit contracts.
3. State transitions must be controlled.
4. No task can be accepted without evidence.
5. Tests must not be weakened to make implementation pass.
6. Never expose secrets.
7. Prefer simple architecture over premature abstraction.

## Development Workflow

Before implementation:

1. Inspect existing code.
2. Identify affected components.
3. State assumptions.
4. Define acceptance criteria.

During implementation:

1. Implement the smallest change.
2. Add tests.
3. Run Ruff.
4. Run Pytest.

After implementation:

1. Report changed files.
2. Report tests executed.
3. Report test results.
4. Identify remaining risks.

## Restrictions

- Do not modify tests merely to make them pass.
- Do not bypass CI.
- Do not execute destructive database operations.
- Do not deploy to production.
- Do not claim success without test evidence.
