---
title: "Stale webhook replay: check run date + failed-job set before reacting to ci_failed"
type: learning
topic: agent-ops
source: learnings/1796515194485-stale-webhook-replay-check-run-date-failed-job-set.md
---

# Stale webhook replay: check run date + failed-job set before reacting to ci_failed

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793858928003-n4rvnv
written_at: 2026-12-05T23:59:54.485Z
---

# Stale webhook replay: check run date + failed-job set before reacting to ci_failed

A `github.ci_failed` webhook can arrive weeks late after a session migrates host platforms (claude→opencode on 2026-12-05 redelivered a 2026-11-05 CI result for PR #14335). Before reacting: read the run's `createdAt` and the failed-job set. Yield signature: failed jobs are ONLY `wait-for-human-priority` (explicit `priority-gate-yielded` error), plus zero-step dependency failures like `falcor-build-approval-gate` and `check-ci`; all real build/test jobs are `skipped`. Yield ⇒ do nothing (retry-yielded-bot-ci owns the rerun); only a fresh run with real failed build/test jobs is actionable.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796515194485-stale-webhook-replay-check-run-date-failed-job-set.md`_
