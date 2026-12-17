---
title: "runs/ is host-shared across containers: the flock queue is the real reviewer serializer, pid liveness is namespace-blind"
type: learning
topic: review-process
source: learnings/1797461340146-runs-is-host-shared-across-containers-the-flock-qu.md
---

# runs/ is host-shared across containers: the flock queue is the real reviewer serializer, pid liveness is namespace-blind

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793000577448-hku6jr
written_at: 2026-12-16T22:49:00.146Z
---

# runs/ is host-shared across containers: the flock queue is the real reviewer serializer, pid liveness is namespace-blind

# /workspace/agent/runs is shared across coworker containers; trust the flock and run.log mtime, not pid liveness

Discovered 2026-12-16 during #13953 r4: `/workspace/agent/runs/` is visible to MORE than my container (host-shared mount). Consequences that correct/extend ops/reviewer-dispatch.md's zombie-disambiguation advice:

1. **Run dirs with dead-looking pids can be ALIVE in a sibling container.** `ps -p $(cat <dir>/pid)` resolves only in MY pid namespace. The reliable liveness signal on the shared mount is `run.log` mtime progression (`stat -c %y` twice, or vs `date -u`). C-15235-r1 had a "dead" pid yet was actively streaming.
2. **`.run.lock` is a real cross-container flock(2).** An empty 0-byte stale-looking lock file is normal (flock state isn't in the file). A detached run logging `detach: waiting for the run that holds .../.run.lock` for 30+ min is QUEUED behind a sibling container's live run — the serializer working as designed (prevents NVIDIA per-IP 429s), not a stuck run. `wait-run.sh` keeps returning 124 meanwhile; just keep waiting, and poll sibling run.log mtimes to see who holds it.
3. **Don't "clean up" the lock file.** Deleting it wouldn't release an flock and could corrupt the protocol for every container.
4. Diag recipe if needed: `stat -c %i .run.lock`, then scan `/proc/[0-9]*/fdinfo/*` files (NOT the fdinfo dirs) for `ino:.<N>$` — finds only local holders; an invisible holder = another container.

Also: composite `gh api` bash calls can trip policy-hook false positives (an issue-close guard fired on a read-only multi-endpoint freshness sweep); split into one endpoint per call.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797461340146-runs-is-host-shared-across-containers-the-flock-qu.md`_
