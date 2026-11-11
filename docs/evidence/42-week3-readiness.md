# Week 3 readiness check

Date: 2026-11-11
Repo: `/home/user/autonomous-digital-factory`, HEAD at time of check: faec53f
plus the fixes below.

## Checked

| Check | Before | After |
|---|---|---|
| Working tree | clean, up to date with origin | clean |
| `docker compose config --services` | only `adf-verifier` — `compose.yaml` shadowed `docker-compose.yml`, so Postgres was outside the compose project | `adf-verifier`, `postgres` |
| Postgres | container running from the old file, unmanaged | healthy, `SELECT 1 -> 1` through compose |
| `docs/runbooks/` | missing (page's §13 structure) | `verification.md`, `recovery.md` |
| CLAUDE.md | Week 1 text | **unchanged** — protected-file approval timed out; proposal staged at `docs/evidence/CLAUDE-md-proposed-week3.md` |
| Branch | work landed on `main` | unchanged; page asks for `feature/week-03-engineering-harness` before Week 3 work |
| Capstone tasks | 1 (ADF-W3-001) | 1; the page's "10 engineering tasks" target is not implemented |
| Live Claude Code session | not executed | not executed; hooks/skills/agents tested as files and subprocesses |

## Verified commands

```
docker compose config --services      -> adf-verifier, postgres
docker inspect adf-postgres           -> healthy
docker compose exec -T postgres psql  -> 1
.venv/bin/pytest -q                   -> 251 passed
.venv/bin/ruff check .                -> All checks passed
docker compose run --rm adf-verifier  -> 251 passed
```

## Open items before calling Week 3 "started"

1. Approve (or apply) the CLAUDE.md expansion — gate G1 stays PARTIAL until then.
2. Decide the branch policy: page says `git switch -c
   feature/week-03-engineering-harness`; the Week 3 work is already on `main`.
3. The page's header promises "10 engineering tasks"; only the ADF-W3-001
   capstone exists.
