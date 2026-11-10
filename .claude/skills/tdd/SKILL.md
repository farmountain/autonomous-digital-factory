---
name: tdd
description: Apply test-driven development to a software change. Use when implementing a new behavior, fixing a defect, or modifying existing business logic.
---

# TDD Skill

## Objective

Implement behaviour through a verified red-green-refactor cycle.

## Preconditions

- A task ID exists.
- The requirement is understood and acceptance criteria are available.
- The relevant module and test structure have been inspected.

## Procedure

### Step 1 — Understand

Identify expected behaviour, current behaviour, inputs and outputs, boundary
conditions, failure conditions and the acceptance criteria in scope.

### Step 2 — Write a failing test

Express the required behaviour as a test, run it, and confirm it fails for the
expected reason. A failure caused by an import error or a broken environment is
not a red state.

### Step 3 — Implement

Make the smallest implementation change that satisfies the test. Do not modify
unrelated modules.

### Step 4 — Green

Run the targeted test and confirm it passes.

### Step 5 — Regression

Run related tests, then the complete suite.

### Step 6 — Refactor

Improve structure without changing observable behaviour, then re-run the tests.

## Output

Report the task ID, the test added, the initial failure evidence, the
implementation summary and the passing test evidence.

## Prohibited

- Writing implementation before the failing test.
- Weakening or deleting an existing assertion.
- Claiming a pass without the command output.

## Completion criteria

Targeted test green, full suite green, evidence recorded.
