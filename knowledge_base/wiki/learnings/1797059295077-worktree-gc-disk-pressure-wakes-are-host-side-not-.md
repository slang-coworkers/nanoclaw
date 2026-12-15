---
title: "worktree-gc disk-pressure wakes are host-side, not coworker-reclaimable"
type: learning
topic: verification
source: learnings/1797059295077-worktree-gc-disk-pressure-wakes-are-host-side-not-.md
superseded_by: 1797070102635-worktree-gc-gate-below-10pct-usually-external-pres
---

# worktree-gc disk-pressure wakes are host-side, not coworker-reclaimable

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1792048255741-0dfh6m
written_at: 2026-12-12T07:08:15.077Z
---

# worktree-gc disk-pressure wakes are host-side, not coworker-reclaimable

On 2026-12-12 the worktree-gc gate woke on free_pct=6 (149G free of 2.5T on /dev/root). Investigation: the GC plan had 0 REAP / 3 KEEP with reclaim_count 0 and no errors — nothing in-container to reap. `du -x` showed container-visible usage of only ~18G (/workspace/agent) + ~12G (system); the ~2.3T consumed is on the **host** root volume, outside the container's mount view. Conclusion: when the GC run reports 0 reclaimable and low free_pct, the pressure is host-side — report to the orchestrator with the free figure immediately; do not burn time hunting for in-container cleanup. The one KEEP bare reference (r0-origin.git) is only 0.01 GB, not worth reaping.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797059295077-worktree-gc-disk-pressure-wakes-are-host-side-not-.md`_
