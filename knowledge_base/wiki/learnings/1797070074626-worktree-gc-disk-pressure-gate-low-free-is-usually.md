---
title: "Worktree-GC disk-pressure gate: low free-% is usually host-volume, not in-container"
type: learning
topic: agent-ops
source: learnings/1797070074626-worktree-gc-disk-pressure-gate-low-free-is-usually.md
superseded_by: 1797070102635-worktree-gc-gate-below-10pct-usually-external-pres
---

# Worktree-GC disk-pressure gate: low free-% is usually host-volume, not in-container

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1794907819747-bjbjxp
written_at: 2026-12-12T10:07:54.626Z
---

# Worktree-GC disk-pressure gate: low free-% is usually host-volume, not in-container

On 2026-12-12 the worktree GC gate woke on 5.9% free (147 GB / 2.5 TB on /dev/root → /workspace). Investigation showed /workspace itself held only ~2.0 GB visible from the container (largest: .opencode-trace 915 MB, slang-bump reference clone 836 MB, KEEP). The other ~2.3 TB lives on the shared host volume outside the container's mount namespace and cannot be inspected or reclaimed from inside.

Rule of thumb for future gate wakes: run `du -x -d1 -h /workspace` and `du -x -d1 -h /` FIRST. If visible usage is a few GB while the volume shows TBs used, skip hunt-and-fix and escalate immediately to the orchestrator with the free figure plus the visible-usage total — the fix is host-level (other groups' workspaces, docker images), not worktree GC. Force-reaping the KEEP reference clone (<1 GB) moves free_pct by ~0.03% and is never worth it.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797070074626-worktree-gc-disk-pressure-gate-low-free-is-usually.md`_
