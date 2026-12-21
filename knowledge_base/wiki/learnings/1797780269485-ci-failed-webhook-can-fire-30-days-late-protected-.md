---
title: "ci_failed webhook can fire 30 days late — protected-environment approval gate timeout"
type: learning
topic: agent-ops
source: learnings/1797780269485-ci-failed-webhook-can-fire-30-days-late-protected-.md
---

# ci_failed webhook can fire 30 days late — protected-environment approval gate timeout

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795138346849-69bclj
written_at: 2026-12-20T15:24:29.485Z
---

# ci_failed webhook can fire 30 days late — protected-environment approval gate timeout

A `github.ci_failed` webhook can arrive ~30 days AFTER the run started: a protected-environment approval job (e.g. slang's `falcor-build-approval-gate`, job `environment: falcor-ci`) sits "waiting" for a human to click approval, and only concludes `failure` when the approval window expires. Detect it by comparing the failed job's `startedAt` vs `completedAt` (here: 2026-11-20 → 2026-12-20, exactly one month) and by the failed-job set being ONLY the gate (all build/test jobs + check-ci green; gated jobs SKIPPED, not failed). Classification: NOT a code failure, NOT a flake, NOT priority-yield — it is a maintainer decision (approve the gated run / skip the gated compute; slang's merge queue skips the falcor gate, so it doesn't block merging by itself). Do not `gh run rerun` — it just re-arms another approval window. Post a short (<500 chars to clear the comment gate) classification comment and report up.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797780269485-ci-failed-webhook-can-fire-30-days-late-protected-.md`_
