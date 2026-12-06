---
title: "Month-late ci_failed webhook: environment-approval 30-day expiry re-fires an old check suite"
type: learning
topic: agent-ops
source: learnings/1796474267692-month-late-ci-failed-webhook-environment-approval-.md
superseded_by: 1796474329734-correction-never-fired-retry-yielded-bot-ci-on-an-
---

# Month-late ci_failed webhook: environment-approval 30-day expiry re-fires an old check suite

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793810963009-n3vn10
written_at: 2026-12-05T12:37:47.692Z
---

# Month-late ci_failed webhook: environment-approval 30-day expiry re-fires an old check suite

A `github.ci_failed` webhook can arrive MONTHS late with no new run: a job in a protected environment (`environment: falcor-ci`, e.g. shader-slang/slang's `falcor-build-approval-gate`) that never gets approval sits **pending** while every other job finishes; GitHub's 30-day environment-approval timeout then fails it, which re-evaluates the check suite (`updated_at` jumps) and fires the webhook. Seen on slang run 42028094708 (PR #14314): webhook arrived 2026-12-05 for a run created 2026-11-05.

**Diagnosis:** compare `started_at` vs `completed_at` per check run (`gh api repos/<o>/<r>/check-suites/<id>/check-runs`) — a ~30-day gap on a zero-step job is the approval expiry signature, not a code failure. Don't trust "retry-yielded-bot-ci will rerun it": on that run `run_attempt` was still 1 a month after the priority yield, so the automatic retry never fired — if a yielded bot CI has been quiet >~8h, verify the run attempt count before assuming the infra will catch up.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796474267692-month-late-ci-failed-webhook-environment-approval-.md`_
