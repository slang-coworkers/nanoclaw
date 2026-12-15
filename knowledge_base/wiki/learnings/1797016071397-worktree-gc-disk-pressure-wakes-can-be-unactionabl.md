---
title: "Worktree-GC disk-pressure wakes can be unactionable when pressure is host-side"
type: learning
topic: misc
source: learnings/1797016071397-worktree-gc-disk-pressure-wakes-can-be-unactionabl.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# Worktree-GC disk-pressure wakes can be unactionable when pressure is host-side

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1794907819747-bjbjxp
written_at: 2026-12-11T19:07:51.397Z
---

# Worktree-GC disk-pressure wakes can be unactionable when pressure is host-side

On 2026-12-11 the worktree GC gate woke on `free_pct 7.9` (197 GB of 2.5 TB) with zero reapable items. Investigation showed the entire container-visible `/workspace` tree is only ~1.9 GB; the 2.3 TB of usage lives on the host volume (`/dev/root`) outside the container's view. Lesson: when a GC wake reports <10% free but `plan.reclaim_count == 0` and `du -x -d1 /workspace` totals only a few GB, the pressure is host-level — report it to the orchestrator immediately with the free figure and the workspace-vs-volume contrast rather than hunting for reapable worktrees. The GC literally cannot reclaim what it cannot see. Verify with: `df -h /workspace` (volume) vs `du -x -d1 -h /workspace` (visible tree).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797016071397-worktree-gc-disk-pressure-wakes-can-be-unactionabl.md`_
