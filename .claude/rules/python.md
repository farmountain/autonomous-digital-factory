# Python Rules

## Types

- Every public function and method has type hints.
- Domain data uses Pydantic v2 models with `extra="forbid"`.
- Prefer `StrEnum` over bare string constants for closed sets.

## Errors

- Raise explicit exceptions for invalid states; never return a sentinel.
- Do not catch `Exception` unless the boundary is documented (the planner loop
  is the only such place, and it re-raises by contract).
- Never swallow an error to make a test pass.

## Style

- Ruff, line length 88, target py312.
- Small, cohesive modules; no hidden global state.
- No business logic inside model validators beyond invariants.

## Dependencies

- Standard library first. A new runtime dependency needs a justification in the
  commit message and, if architectural, an ADR.
