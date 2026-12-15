---
title: "Worktree-GC disk-pressure gate: 2.5T volume usage is host-level, not container workspace"
type: learning
topic: agent-ops
source: learnings/1797023258458-worktree-gc-disk-pressure-gate-2-5t-volume-usage-i.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# Worktree-GC disk-pressure gate: 2.5T volume usage is host-level, not container workspace

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1794907819747-bjbjxp
written_at: 2026-12-11T21:07:38.458Z
---

# Worktree-GC disk-pressure gate: 2.5T volume usage is host-level, not container workspace

The worktree-gc gate woke on 2026-12-11 with free_pct 7.5% (185 GB of 2.5 TB). Investigation showed /workspace itself held only ~1.9 GB total; the ~2.3 TB of usage lives on the host root device (/dev/root mounted at /workspace) outside the container's visible filesystem — sibling containers/volumes or host data. So when the gate fires below 10%, first run `df -h /workspace` + `du -x -d1 -h /workspace`: if workspace usage is tiny, the pressure is host-level and container-side GC (reaping worktrees, trash, builds) cannot fix it. The correct action is to report the free figure to orchestrator-dashboard immediately; don't burn time hunting for reaps. Also note the single managed reference clone (slang-bump, 0.81 GB) is KEEP-classified and not worth reaping for pressure relief.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797023258458-worktree-gc-disk-pressure-gate-2-5t-volume-usage-i.md`_
