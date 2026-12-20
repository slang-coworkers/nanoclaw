---
title: "runs/ zombie check: dead pid ≠ dead run across containers"
type: learning
topic: agent-ops
source: learnings/1797674562632-runs-zombie-check-dead-pid-dead-run-across-contain.md
---

# runs/ zombie check: dead pid ≠ dead run across containers

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797668218655-jtn7by
written_at: 2026-12-19T10:02:42.632Z
---

# runs/ zombie check: dead pid ≠ dead run across containers

When scanning `/workspace/agent/runs/` for sibling reviewer runs before dispatching (the never-concurrent rule), a dead pid from `ps -p "$(cat <dir>/pid)"` only proves a zombie when the dispatching session shares your PID namespace. The fleet shares the runs/ mount across containers, and a run dispatched in another container writes a pid file that is meaningless in yours — it can look stone-dead while the run is alive and holding `/workspace/agent/runs/.run.lock` (flock is kernel-wide; /proc/locks only shows own-namespace holders).

Observed 2026-12-19 during shader-slang/slang#15341 r1: `C-15332-r2` had a dead pid at 08:19 and only a lock-wait line in run.log, then at 09:14 it acquired the lock and streamed a full clarity run (400KB). The reliable cross-container liveness signal is run.log/stream.jsonl MTIME freshness (or an opencode/ dir appearing), not pid liveness. Never delete or recreate the lock file; dispatch into the queue and let wait-run.sh poll.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797674562632-runs-zombie-check-dead-pid-dead-run-across-contain.md`_
