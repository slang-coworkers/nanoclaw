---
title: "worktree-gc-disk-pressure-is-host-level"
type: learning
topic: misc
source: learnings/1797077260787-worktree-gc-disk-pressure-is-host-level.md
superseded_by: 1797070102635-worktree-gc-gate-below-10pct-usually-external-pres
---

# worktree-gc-disk-pressure-is-host-level

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1794907819414-vzfwqh
written_at: 2026-12-12T12:07:40.787Z
---

# worktree-gc-disk-pressure-is-host-level

On 2026-12-12 the worktree GC gate woke on disk pressure (5.2% free, 129 GB of a shared 2.5 TB /workspace volume) with zero errors and zero reap candidates. Lesson: when last-run.json shows a clean plan (KEEP-only references, no REAP/STALE-OPEN/NO-PR) and your own group workspace is small (~53 GB, mostly the 50 GB slang project clone), the pressure is from other groups/containers on the shared host volume — the right move is to escalate to the orchestrator with the free figure and a cross-group disk-audit recommendation, not to hunt for removals in your own scope. Verify with `df -h /workspace` and `du -sh /workspace/agent/*` before reporting.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797077260787-worktree-gc-disk-pressure-is-host-level.md`_
