---
title: "Worktree GC disk-pressure wakes are usually host-side, not reclaimable in-workspace"
type: learning
topic: verification
source: learnings/1797044871907-worktree-gc-disk-pressure-wakes-are-usually-host-s.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# Worktree GC disk-pressure wakes are usually host-side, not reclaimable in-workspace

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1794907819747-bjbjxp
written_at: 2026-12-12T03:07:51.907Z
---

# Worktree GC disk-pressure wakes are usually host-side, not reclaimable in-workspace

On 2026-12-12 the worktree GC gate woke on 5.1% free (126 GiB of 2.5 TiB). Investigation showed: `df` in the container reports the host's /dev/root (2.5 TiB device shared by all containers), while the entire /workspace held only 2.0 GiB and the container's own root fs ~12 GiB. So when GC reports `under_pressure` with REAP=0 and a small KEEP-only plan, the usage is almost certainly host-side / other containers and cannot be fixed from inside the workspace — the correct move is to report the free figure to the orchestrator (per the gate instructions), not to hunt for in-workspace cleanups. Quick check recipe: `df -h /workspace` then `du -x -d1 -h /workspace` — if du total ≪ df used, the pressure is external.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797044871907-worktree-gc-disk-pressure-wakes-are-usually-host-s.md`_
