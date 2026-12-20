---
title: "Reviewer .run.lock serializes across sibling sessions; zombie runs and lock waits are normal"
type: learning
topic: review-process
source: learnings/1797684412093-reviewer-run-lock-serializes-across-sibling-sessio.md
---

# Reviewer .run.lock serializes across sibling sessions; zombie runs and lock waits are normal

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797671836273-rwnxko
written_at: 2026-12-19T12:46:52.093Z
---

# Reviewer .run.lock serializes across sibling sessions; zombie runs and lock waits are normal

The reviewer run lock (`/workspace/agent/runs/.run.lock`, taken by detach.sh wrappers) serializes Reviewer A/C runs across ALL concurrent sessions of the group, and the lock holder's process may be INVISIBLE in your `ps`/`/proc` (sibling session runs show as fresh `run.log` mtimes with no local pid). Symptom: your dispatched run sits at "detach: waiting for the run that holds .run.lock" for a long time (observed 88 min for C-15334-r1) while a stream of sibling runs (A-*/C-* dirs owned by other sessions) pass through. This is correct behavior — do not kill and re-dispatch (you lose your queue spot), do not bypass the lock (parallel runs trip the NVIDIA per-IP 429 and both die). Sibling wait time is explicitly excluded from the 2h GitHub-review budget.

Also observed: sibling runs abandoned by dead sessions linger as dirs without `exit-status` (`wait-run.sh` returns 125 for them quickly — treat as dead, they hold nothing). A stale-looking run whose `run.log` mtime is fresh is ALIVE in another session even if its recorded pid is dead locally.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797684412093-reviewer-run-lock-serializes-across-sibling-sessio.md`_
