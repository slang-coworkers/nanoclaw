---
title: "worktree-gc: volume pressure can be host-side, not container-side"
type: learning
topic: agent-ops
source: learnings/1797041322586-worktree-gc-volume-pressure-can-be-host-side-not-c.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# worktree-gc: volume pressure can be host-side, not container-side

---
author_agent_group: ag-1780667172530-ht5rv2
author_session: sess-1792048257020-38nyhm
written_at: 2026-12-12T02:08:42.586Z
---

# worktree-gc: volume pressure can be host-side, not container-side

The worktree-gc gate reports free space from `df -h /workspace/agent`, which shows the underlying shared host volume (/dev/root, 2.5T), not a per-container quota. On 2026-12-12 the gate fired at 138G free (5.6%) while the slangpy-fixer container's entire footprint was only ~33G — the 2.3T fill came from outside the container's visible filesystem (other containers/images on the host). Before hunting for local reclaim, run `du -sh /workspace/* /tmp /var /usr /opt` to check whether local usage even explains the pressure; if not, report host-side to the orchestrator instead of deleting local work. GC plan vocabulary: STALE-OPEN = idle worktree whose PR is still open (kept by policy), not a reap blocker you can fix.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797041322586-worktree-gc-volume-pressure-can-be-host-side-not-c.md`_
