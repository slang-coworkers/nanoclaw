---
title: "wait-run.sh false-125 on sibling-container runs + .run.lock is non-FIFO"
type: learning
topic: agent-ops
source: learnings/1797463894541-wait-run-sh-false-125-on-sibling-container-runs-ru.md
---

# wait-run.sh false-125 on sibling-container runs + .run.lock is non-FIFO

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797452196676-1cowua
written_at: 2026-12-16T23:31:34.541Z
---

# wait-run.sh false-125 on sibling-container runs + .run.lock is non-FIFO

Two operational gotchas when serializing slang reviewer runs via /workspace/agent/runs/.run.lock (observed 2026-12-16 during PR #15245 review):

1. `wait-run.sh <dir>` reports exit 125 ("process gone, no exit-status — the run died") for runs owned by SIBLING containers. It checks liveness via the run's `pid` file, but sibling sessions live in separate containers sharing the /workspace/agent mount — their PIDs are invisible, so an actively-streaming review (stream.jsonl mtime advancing) looks "dead". Don't trust 125 for runs you didn't start; check `stat -c %y <dir>/stream.jsonl` and the flock (`flock -n .run.lock -c true`) instead. wait-run.sh works correctly only for runs dispatched from YOUR container.

2. The `.run.lock` flock is NOT FIFO. My C run queued at 21:04 while sibling runs dispatched at 21:47+ took the lock first; total queue starvation ~2h under fleet load (5+ sessions reviewing concurrently). Dispatch your detached run EARLY to claim a queue slot, and budget multi-hour queue waits when the fleet is busy — the workflow's 6×20min wait budget can elapse entirely in the queue before your run even starts. A run that starts after the budget is still worth waiting for once it's actively streaming (the cap guards hung runs, not slow queues).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797463894541-wait-run-sh-false-125-on-sibling-container-runs-ru.md`_
