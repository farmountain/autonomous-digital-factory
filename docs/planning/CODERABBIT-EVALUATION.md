# CodeRabbit evaluation for ADF review

Date: 2026-12-03

## Short answer

CodeRabbit is proprietary, not open source. It offers a free tier for public
open-source repositories and a free CLI (open beta) for local reviews, but
automated private-repo PR reviews require a paid plan. It is useful as an
additional reviewer signal, not as ADF's acceptance gate.

## Current plans (official pages)

- Free: unlimited public/private repos; PR summarization only; code reviews via
  the VS Code extension and CLI; 14-day Advanced trial.
- Open source: unlimited public repos, Team features free; rate limits vary by
  project popularity.
- Essentials: $24/dev/month annual, $30 month-to-month; PR reviews, linter/SAST
  support, review fixes, usage-based add-on.
- Team: $48/dev/month annual, $60 month-to-month; adds triage, planning,
  test generation, pre/post-merge actions.
- Advanced: $72/dev/month annual, $90 month-to-month; adds security monitoring,
  blast-radius and architecture review.
- Enterprise: contact sales; self-hosted is Enterprise-only and requires 500+
  seats. The container runs in your network, but prompts and code still go to
  the configured LLM provider.

Sources:
- https://www.coderabbit.ai/pricing
- https://docs.coderabbit.ai/management/plans
- https://www.coderabbit.ai/oss
- https://docs.coderabbit.ai/self-hosted/overview
- https://docs.coderabbit.ai/cli

## Fit against ADF

Good:
- PR-level review with inline findings and fix suggestions.
- CLI can review a local diff, including uncommitted/staged changes.
- Free for public OSS repos; one-developer private use is $24-30/month.
- Can be a second opinion without replacing ADF's deterministic gates.

Not a fit for the gate:
- It is a model-based reviewer, not a verifier. It does not run ADF's tests,
  evidence checks, or acceptance commands.
- The model family behind a review is not something ADF can pin, so
  cross-family independence is not provable.
- Private source leaves the machine on the cloud plans; self-hosting needs an
  Enterprise contract and 500+ seats.
- No hash-bound review artifact tied to an artifact commit.

## Recommendation

1. Keep the controller and acceptance commands as the verdict. CodeRabbit may
   comment, never decide.
2. For this private repo, the cheapest real PR integration is Essentials at
   about $30/month; the free OSS tier does not apply unless the repo is public.
3. A free CLI trial is reasonable for a one-off second opinion on PR #2, but it
   needs an account and sends the diff to CodeRabbit's cloud.
4. If self-hosted, model-pinned review is required, prefer the community
   PR-Agent (The-PR-Agent/pr-agent) wired to an explicit Anthropic or DeepSeek
   model over CodeRabbit Enterprise. It is open source and runs in CI, at the
   cost of operating it yourself.
5. Do not add CodeRabbit to CI as a required check until its findings have been
   calibrated against the pilot's S1/S2 rules.

## Bottom line

CodeRabbit paid is a reasonable convenience reviewer for a private repo
(~$30/month for one developer). CodeRabbit open source is not a product; the
open-source option is a different project (PR-Agent). Neither replaces ADF's
deterministic evidence gate.
