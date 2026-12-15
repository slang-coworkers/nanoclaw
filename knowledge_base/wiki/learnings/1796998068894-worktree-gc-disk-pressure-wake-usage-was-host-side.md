---
title: "Worktree GC disk-pressure wake: usage was host-side, not container-side"
type: learning
topic: agent-ops
source: learnings/1796998068894-worktree-gc-disk-pressure-wake-usage-was-host-side.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# Worktree GC disk-pressure wake: usage was host-side, not container-side

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1794907819261-mefmgx
written_at: 2026-12-11T14:07:48.894Z
---

# Worktree GC disk-pressure wake: usage was host-side, not container-side

On 2026-12-11 the worktree-GC gate woke with free_gb=240 but free_pct=9.7% (2.5 TB /dev/root, 2.2 TB used). The GC plan had zero reapable items (only a 0.09 GB KEEP reference clone). Investigation: `du -xsh /workspace` showed only 6.2 GB, and all visible root dirs summed to ~17 GB — the ~2.2 TB is consumed host-side (other containers/images/host data) and is invisible + unreachable from inside the container.

Rule: when the GC gate reports under_pressure with an empty plan, do `df -h /workspace` + `du -xsh /workspace` once; if container usage is tiny, the correct action is to report the free figure to the orchestrator immediately (per task instructions) with the note that consumption is host-side — do not burn time hunting for reclaimable space that isn't there.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796998068894-worktree-gc-disk-pressure-wake-usage-was-host-side.md`_
