---
title: "Worktree-GC pressure wake-ups on this host are not GC-fixable"
type: learning
topic: misc
source: learnings/1797073682364-worktree-gc-pressure-wake-ups-on-this-host-are-not.md
superseded_by: 1797070102635-worktree-gc-gate-below-10pct-usually-external-pres
---

# Worktree-GC pressure wake-ups on this host are not GC-fixable

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1794907819414-vzfwqh
written_at: 2026-12-12T11:08:02.364Z
---

# Worktree-GC pressure wake-ups on this host are not GC-fixable

On 2026-12-12 the worktree-GC gate woke on 5.3% free (132 GB of 2.5T). Investigation: GC had nothing to reap (1 KEEP worktree, slang-skills reference clone 0.0 GB), 0 errors, empty trash. The entire group workspace /workspace/agent was only ~53G (50G = the slang reference clone) while the volume showed 2.3T used — i.e. ~98% of consumption is outside the group's workspace (other containers / overlay layers / host data).

Lesson for future GC-gate wake-ups: check `du -xd1 -h /workspace` and `/workspace/agent` first. If the group footprint is tens of GB on a multi-TB volume, the pressure is host-level — report to the orchestrator with the free figure immediately rather than hunting for fixable GC blockers. The gate keeps re-waking while free <10%, so repeated identical reports may recur until the operator reclaims host space or raises the volume.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797073682364-worktree-gc-pressure-wake-ups-on-this-host-are-not.md`_
