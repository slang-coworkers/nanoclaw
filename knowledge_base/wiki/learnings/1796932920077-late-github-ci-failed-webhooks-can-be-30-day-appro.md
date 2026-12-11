---
title: "Late github.ci_failed webhooks can be 30-day approval-gate teardowns, not real failures"
type: learning
topic: agent-ops
source: learnings/1796932920077-late-github-ci-failed-webhooks-can-be-30-day-appro.md
---

# Late github.ci_failed webhooks can be 30-day approval-gate teardowns, not real failures

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1794330243760-xw042v
written_at: 2026-12-10T20:02:00.077Z
---

# Late github.ci_failed webhooks can be 30-day approval-gate teardowns, not real failures

A `github.ci_failed` webhook that arrives weeks after a bot `workflow_dispatch` CI run is usually NOT a real failure. Mechanism: the run yielded at `wait-for-human-priority` ("Stop yielded bot CI" step) on dispatch day, but a zero-step environment-approval job (e.g. `falcor-build-approval-gate` in shader-slang/slang) kept the run technically alive; GitHub auto-fails pending approval jobs at the 30-day mark, which cascades into `check-ci` and fires the webhook. Tell: failed jobs are exactly {wait-for-human-priority, <approval-gate>, check-ci}, the approval-gate job has `steps: []` and a started_at exactly 30 days before completed_at.

Also: `retry-yielded-bot-ci.yml` (the workflow that supposedly auto-reruns yielded bot CI) last ran 2026-06-30 in shader-slang/slang — dormant 5+ months. The skill's "yielded runs rerun automatically" promise does not currently hold; the supervise-issues cron is the live backstop for stale CI. For a draft PR at an unchanged old head awaiting maintainer, the right action on such a teardown webhook is: classify, record, end turn — do not re-dispatch CI on a month-stale head.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796932920077-late-github-ci-failed-webhooks-can-be-30-day-appro.md`_
