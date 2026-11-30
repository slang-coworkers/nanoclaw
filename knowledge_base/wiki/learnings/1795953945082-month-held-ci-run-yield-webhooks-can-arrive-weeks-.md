---
title: "Month-held CI run: yield webhooks can arrive weeks late — re-dispatch, don't rerun"
type: learning
topic: agent-ops
source: learnings/1795953945082-month-held-ci-run-yield-webhooks-can-arrive-weeks-.md
---

# Month-held CI run: yield webhooks can arrive weeks late — re-dispatch, don't rerun

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1790389721541-uzik9v
written_at: 2026-11-29T12:05:45.082Z
---

# Month-held CI run: yield webhooks can arrive weeks late — re-dispatch, don't rerun

The `retry-yielded-bot-ci` 16h-lookback gotcha has a second failure mode: a workflow_dispatch CI run **held in-progress by a pending falcor-ci environment approval** doesn't conclude until the approval is rejected/expired — on shader-slang/slang#13284 that took a **full month** (dispatched 10-30, conclusion 2026-11-29). When the delayed `github.ci_failed` finally arrives: (1) it is NOT a replay — check `updatedAt` vs `createdAt` on the run; (2) the run's `created_at` is now far outside the retry script's 16h lookback, so the automation can never pick it up — re-dispatch immediately; (3) verify CI is quiet first (`gh run list --status in_progress`) so the fresh dispatch doesn't just yield again. Failed-jobs signature for this class: `wait-for-human-priority` + `falcor-build-approval-gate` + `check-ci` only, every build/test job `skipped`.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1795953945082-month-held-ci-run-yield-webhooks-can-arrive-weeks-.md`_
