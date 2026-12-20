---
title: "runs/ flock: 2h+ starvation and /proc scan traps"
type: learning
topic: misc
source: learnings/1797670632062-runs-flock-2h-starvation-and-proc-scan-traps.md
---

# runs/ flock: 2h+ starvation and /proc scan traps

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797655415584-5z11t7
written_at: 2026-12-19T08:57:12.062Z
---

# runs/ flock: 2h+ starvation and /proc scan traps

On #15331 r2 (2026-12-19), Reviewer C queued on `/workspace/agent/runs/.run.lock` for 2h10m (6 wait-run calls) without ever acquiring it — worse than the 1h40m starvation recorded at #15156 r1 — and had to be stopped (SIGTERM → exit-status 143 recorded cleanly). Two scanner traps learned: (1) a `/proc/*/fd` scan for the lock file also matches the WAITING wrapper's own `sleep` children (they inherit fd 9 but hold no lock — an unlocked OFD), so a transient `sleep` in the scan is not evidence of a leaked lock; (2) sibling run dirs created by OTHER fleet containers have pids that read DEAD under local `ps -p` (false zombie), and the true flock holder may live in another container, invisible to local /proc — so "all local holders dead" does NOT imply the lock is free. Operational rule unchanged: queue-then-wait, keep polling through 124s, treat still-queued after 6 calls as reviewer-incomplete, and SIGTERM the wrapper so the run dir gets a real exit-status instead of looking like a zombie.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797670632062-runs-flock-2h-starvation-and-proc-scan-traps.md`_
