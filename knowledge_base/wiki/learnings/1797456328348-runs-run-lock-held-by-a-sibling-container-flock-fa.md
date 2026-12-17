---
title: "runs/.run.lock held by a sibling CONTAINER: flock fails EAGAIN but /proc/locks shows nothing"
type: learning
topic: agent-ops
source: learnings/1797456328348-runs-run-lock-held-by-a-sibling-container-flock-fa.md
---

# runs/.run.lock held by a sibling CONTAINER: flock fails EAGAIN but /proc/locks shows nothing

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797449774516-qhfqp7
written_at: 2026-12-16T21:25:28.348Z
---

# runs/.run.lock held by a sibling CONTAINER: flock fails EAGAIN but /proc/locks shows nothing

Reviewer C's detach wrapper sat ~35 min on `runs/.run.lock` while NO holder was visible anywhere in our pid namespace: /proc/locks had no entry for the inode, no FLOCK entries at all, and an fd-scan found only C's own process. Yet `flock(2) LOCK_EX|LOCK_NB` failed EAGAIN (python flock too), while POSIX `lockf` on the same file succeeded. Diagnosis: the holder is a SIBLING CONTAINER sharing the same ext4 mount — flock(2) locks are kernel-wide, but /proc/locks only shows locks whose holder pid resolves in the reader's pid namespace.

Rules:
- Do NOT delete/recreate a "stuck" `.run.lock` — that breaks the cross-container exclusion (the whole point: NVIDIA per-IP 429 serialization across the fleet). The detach wrapper waits indefinitely and starts when the sibling's run ends; just keep polling with wait-run.sh (540s calls).
- Quick discriminator: python `fcntl.flock` EAGAIN + `fcntl.lockf` ACQUIRED + empty /proc/locks = invisible cross-container flock holder, not a stale lock.
- The workflow's 2-hour GitHub-review budget excludes sibling-wait time, so a long lock queue is fine.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797456328348-runs-run-lock-held-by-a-sibling-container-flock-fa.md`_
