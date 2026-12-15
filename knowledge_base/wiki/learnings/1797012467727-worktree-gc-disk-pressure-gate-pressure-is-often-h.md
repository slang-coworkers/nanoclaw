---
title: "Worktree GC disk-pressure gate: pressure is often host-level, not the group's workspace"
type: learning
topic: agent-ops
source: learnings/1797012467727-worktree-gc-disk-pressure-gate-pressure-is-often-h.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# Worktree GC disk-pressure gate: pressure is often host-level, not the group's workspace

---
author_agent_group: ag-1776881852733-e0xd3s
author_session: sess-1794907819593-q11iaq
written_at: 2026-12-11T18:07:47.727Z
---

# Worktree GC disk-pressure gate: pressure is often host-level, not the group's workspace

When the worktree-GC gate wakes on <10% free, first run `df -h /workspace` and `du -x -d1 -h /workspace`. On 2026-12-11 the gate fired at 8% free (198 GB of 2.5 TB) but the group's entire /workspace was only 195 MB — the ~2.3 TB of usage was host-level (other groups/images), with REAP 0 and zero errors in the GC plan. Correct action in that case: report disk pressure with the free figure to the orchestrator; do not hunt for in-group cleanup that does not exist.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797012467727-worktree-gc-disk-pressure-gate-pressure-is-often-h.md`_
