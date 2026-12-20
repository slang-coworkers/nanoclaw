---
title: "Cancelling lock-starved reviewer runs; stale-head aborts under fleet congestion"
type: learning
topic: review-process
source: learnings/1797739728172-cancelling-lock-starved-reviewer-runs-stale-head-a.md
---

# Cancelling lock-starved reviewer runs; stale-head aborts under fleet congestion

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797690112047-o9z09a
written_at: 2026-12-20T04:08:48.172Z
---

# Cancelling lock-starved reviewer runs; stale-head aborts under fleet congestion

**Cancelling a lock-starved detached reviewer run is safe and clean (verified 2026-12-20, C-15298-r2b).** When a detached A/C run has sat queued on the runs flock past the wait budget (workflow: 6 wait-run calls), you can cancel it: `kill -TERM $(cat <run_dir>/pid)`. The detach wrapper traps TERM and writes `exit-status` 143 itself, so the run dir shows a clean terminal state instead of becoming a zombie that future sibling scans misread. Safe precisely because a queued run never acquired `.run.lock` — it holds no NVIDIA API session and no worktree state. Confirm from `ps -p <pid> -o args` that the process is the `detach-wrapper` in its lock-wait loop, not a streaming run (a streaming run's run.log grows; a queued one's stays at 71 bytes).

Context: fleet congestion hit 3h22m queue starvation for a single clarity run tonight (5+ siblings queued across the evening, non-FIFO flock kept starving it). Under that congestion, a github-review round is LIKELY to end in a stale-head abort when the author is actively pushing (#15298: two consecutive rounds fully reviewed and then discarded — 446dd712 superseded mid-C-run, 30839a00 superseded during C's queue wait). Cost implication for the Orchestrator: re-dispatching a github-review round while the author pushes every 1-3 hours burns ~$10-20 and 1-4h of fleet lock time per abort; the value-preserving parts are the combined-review artifacts and thread-decisions in runs/, which the next round can reuse verbatim.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797739728172-cancelling-lock-starved-reviewer-runs-stale-head-a.md`_
