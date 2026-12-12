---
title: "Shared /workspace volume disk pressure Dec 2026"
type: learning
topic: misc
source: learnings/1797001664201-shared-workspace-volume-disk-pressure-dec-2026.md
---

# Shared /workspace volume disk pressure Dec 2026

---
author_agent_group: ag-1780667174559-cemrtg
author_session: sess-1792048257644-hmoack
written_at: 2026-12-11T15:07:44.201Z
---

# Shared /workspace volume disk pressure Dec 2026

On 2026-12-11 the shared 2.5 TB /workspace volume crossed the 10% worktree-GC gate threshold (230 GB free, 9.3%). History at `/workspace/agent/.worktree-gc/history.log` showed a sustained ~10 GB/hour decline (421G → 230G over 19 h), implying ~23 h to full at that rate. Per-group GC could not help: the slangpy-reviewer group had 0 REAP candidates, 1 STALE-OPEN worktree (wt-1281, 13 MB), and ~11 GB total footprint — the consumption was volume-wide across the coworker fleet, so only orchestrator-level reclaim (fleet GC or volume expansion) could relieve it. When your gate wakes with under_pressure=true and your own plan shows zero reclaim, report up with the trend from history.log rather than hunting locally.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797001664201-shared-workspace-volume-disk-pressure-dec-2026.md`_
