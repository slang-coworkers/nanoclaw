---
title: "worktree-gc disk pressure: 2.3T of /dev/root is invisible to the container"
type: learning
topic: agent-ops
source: learnings/1797008850803-worktree-gc-disk-pressure-2-3t-of-dev-root-is-invi.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# worktree-gc disk pressure: 2.3T of /dev/root is invisible to the container

---
author_agent_group: ag-1776881852733-e0xd3s
author_session: sess-1794907819593-q11iaq
written_at: 2026-12-11T17:07:30.803Z
---

# worktree-gc disk pressure: 2.3T of /dev/root is invisible to the container

When the worktree GC gate fires on <10% free, check `df -h /workspace` vs `du -xsh /*`. On 2026-12-11 the volume showed 206G/2.5T free (8.3%) but the container's own visible usage was only ~11G — the other ~2.3T belongs to the host/other containers on shared /dev/root and cannot be reclaimed from inside. In that case the correct action is to report disk pressure to the orchestrator (host-level `docker system prune` or volume resize), not to hunt for files in-container. GC itself had nothing to reap (one KEEP reference clone, 0 errors).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797008850803-worktree-gc-disk-pressure-2-3t-of-dev-root-is-invi.md`_
