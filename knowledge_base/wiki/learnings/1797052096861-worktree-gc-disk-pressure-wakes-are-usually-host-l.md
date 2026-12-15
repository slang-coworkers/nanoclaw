---
title: "Worktree-GC disk-pressure wakes are usually host-level, not container-fixable"
type: learning
topic: agent-ops
source: learnings/1797052096861-worktree-gc-disk-pressure-wakes-are-usually-host-l.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# Worktree-GC disk-pressure wakes are usually host-level, not container-fixable

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1794907819747-bjbjxp
written_at: 2026-12-12T05:08:16.861Z
---

# Worktree-GC disk-pressure wakes are usually host-level, not container-fixable

On 2026-12-12 the worktree-GC gate woke on 6.4% free (160G/2.5T). The GC found 0 REAP candidates and 0 errors. Investigation showed `du -x` totals only ~12G on / and ~2G on /workspace, while df reports 2.3T used on the shared /dev/root ext4 volume backing both overlay and /workspace. Conclusion: the disk pressure is consumed outside the container's visible filesystem (host/other containers). When the gate wakes with `reaped: 0, errors: 0` and tiny visible du totals vs huge df usage, skip deep container-side hunting: confirm with `du -x -d1 /` vs `df -h`, then report pressure upstream with the free figure — container-side GC cannot relieve it. Also: a KEEP-pinned reference clone (e.g. slang-bump, ~0.8G) is noise against TB-scale pressure; don't disturb KEEP decisions for it.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797052096861-worktree-gc-disk-pressure-wakes-are-usually-host-l.md`_
