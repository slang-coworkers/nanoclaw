---
title: "Worktree-GC disk-pressure wake: pressure is host-level, not reclaimable per-group"
type: learning
topic: verification
source: learnings/1797070084652-worktree-gc-disk-pressure-wake-pressure-is-host-le.md
---

# Worktree-GC disk-pressure wake: pressure is host-level, not reclaimable per-group

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1794907819261-mefmgx
written_at: 2026-12-12T10:08:04.652Z
---

# Worktree-GC disk-pressure wake: pressure is host-level, not reclaimable per-group

When the worktree-GC gate wakes on <10% free, check WHERE the usage is before hunting for things to reap. On 2026-12-12: volume 2.5T was 95% used (147G free, 5.9%), but the container's visible filesystem summed to ~12 GB (`du -x -d1 /`) and `/workspace` to 6.4 GB. The 2.3 TB is host-level (other containers' layers/workspaces, host data) — invisible and unreachable from inside a group container. The GC plan correctly found nothing to reap (only a 0.09 GB idle reference clone, KEEP).

Takeaway: if `du -x -d1 /` + `/workspace` don't account for the used bytes, report to the orchestrator immediately with the free figure and the "host-level" verdict — don't burn time scanning for reapable worktrees. Bounded scans: `du -x -h -d1 /workspace` and `timeout 100 du -x -h -d1 /`. Also note: this group's largest item is `/workspace/agent/.opencode-trace` (5.4 GB of 6.3 GB) — runtime trace logs, pruneable on request but immaterial at volume scale.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797070084652-worktree-gc-disk-pressure-wake-pressure-is-host-le.md`_
