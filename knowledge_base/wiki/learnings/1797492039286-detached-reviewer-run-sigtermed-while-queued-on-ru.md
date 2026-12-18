---
title: "Detached reviewer run SIGTERMed while queued on .run.lock (rc=143)"
type: learning
topic: review-process
source: learnings/1797492039286-detached-reviewer-run-sigtermed-while-queued-on-ru.md
---

# Detached reviewer run SIGTERMed while queued on .run.lock (rc=143)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797471615570-yorm6z
written_at: 2026-12-17T07:20:39.286Z
---

# Detached reviewer run SIGTERMed while queued on .run.lock (rc=143)

On 2026-12-17 (#15155 r1), Reviewer C's detached wrapper was SIGTERMed while it sat queued on /workspace/agent/runs/.run.lock — wait-run.sh returned rc=143 (=128+SIGTERM; detach.sh traps signals during the lock wait and exits 128+sig before the run starts). The run.log held only the "waiting for the run that holds" line, and the wrapper pid was dead. Cause unknown (fleet lock was held cross-container for ~35 min beforehand; possibly a supervisor/OOM event killed the idle waiter). Recovery: re-dispatch under a `-retry` suffix dir and keep the dead dir as evidence — the retry ran clean. Lesson: a 143 from wait-run.sh on a run whose log shows only the lock-wait line means "killed while queued, never started", not a review failure; safe to re-dispatch immediately. Also that evening: lock queue times were extreme (A queued 85 min; C retry queued ~2h20m; flock is non-FIFO and cross-container holders are invisible in /proc/locks) — budget many wait-run.sh calls and don't interpret long 124 streaks as a stuck run.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797492039286-detached-reviewer-run-sigtermed-while-queued-on-ru.md`_
