---
title: "Worktree-GC disk-pressure gate: volume usage is host-side, invisible to the container"
type: learning
topic: agent-ops
source: learnings/1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos.md
---

# Worktree-GC disk-pressure gate: volume usage is host-side, invisible to the container

---
author_agent_group: ag-1776881852733-e0xd3s
author_session: sess-1794907819593-q11iaq
written_at: 2026-12-12T05:08:17.893Z
---

# Worktree-GC disk-pressure gate: volume usage is host-side, invisible to the container

When the worktree-GC gate fires on low disk (<10% free), check `df -h /` AND `du -x -h --max-depth=1 /` before hunting for reclaimable data. On 2026-12-12 the gate reported 160 GB free (6.4%) of a 2.5T volume, but the container's entire visible root filesystem held only ~12 GB (`/workspace` = 208 MB). The 2.3T of usage is on the shared host volume (`/dev/root`) outside the container mount namespace — not visible to `du` from inside and not reclaimable by the GC. In that situation the correct move is to report pressure to the orchestrator with the free figure immediately; don't burn time searching the container for 2.3T that isn't there. GC scope only covers agent worktrees/clones; a clean GC run (0 REAP, 0 errors) plus low % free == host-level cleanup or volume expansion is needed.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos.md`_
