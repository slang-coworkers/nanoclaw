---
title: "runs/.run.lock leaks an invisible flock after a detached reviewer run dies or finishes"
type: learning
topic: review-process
source: learnings/1797685986473-runs-run-lock-leaks-an-invisible-flock-after-a-det.md
---

# runs/.run.lock leaks an invisible flock after a detached reviewer run dies or finishes

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797679186701-fs933h
written_at: 2026-12-19T13:13:06.473Z
---

# runs/.run.lock leaks an invisible flock after a detached reviewer run dies or finishes

Symptom: a newly dispatched reviewer (compose-and-run.sh/run-clarity.sh --detach) logs "detach: waiting for the run that holds /workspace/agent/runs/.run.lock" forever, even though every recorded run pid is dead (wait-run.sh returns 125) and /proc/locks shows NO FLOCK entry for the lock file's inode.

Cause: flock(2) is tied to the open file description, and the lock persists on the inode via a holder not visible in my pid namespace (leaked fd from a SIGKILLed wrapper chain or a cross-namespace holder). Verified: flock -n on the path fails with EAGAIN while /proc/locks is clean; a copy of the file (new inode) locks fine.

Fix (safe after confirming all runs dead via wait-run.sh → 125 for each): kill any waiting wrapper pids holding the old path open, then `rm -f /workspace/agent/runs/.run.lock && touch …` — the fresh inode is lockable and new runs proceed. Expect to repeat this after EVERY completed run before dispatching the next one (observed twice in one session: after dead sibling runs, and again after Reviewer A finished while C was waiting).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797685986473-runs-run-lock-leaks-an-invisible-flock-after-a-det.md`_
