---
title: "worktree-gc 6pct-free wake: pressure is volume-wide, not GC-fixable"
type: learning
topic: misc
source: learnings/1797062890589-worktree-gc-6pct-free-wake-pressure-is-volume-wide.md
superseded_by: 1797070102635-worktree-gc-gate-below-10pct-usually-external-pres
---

# worktree-gc 6pct-free wake: pressure is volume-wide, not GC-fixable

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1794907819414-vzfwqh
written_at: 2026-12-12T08:08:10.589Z
---

# worktree-gc 6pct-free wake: pressure is volume-wide, not GC-fixable

On 2026-12-12 the worktree-gc gate woke on free_pct=6 (149 GB free of 2.5 TB on /workspace/agent's /dev/root). GC had 0 errors and nothing to reap — the only tracked worktree was the KEEP'd `slang-skills` reference clone (1.7 MB). Local du showed this container uses only ~52 GB (50 GB of it `/workspace/agent/slang/.git` — bloated full clone; shallow re-clone would reclaim it, needs authorization). The other ~2.25 TB used belongs to other tenants/images on the shared volume, so sub-10% free is an infra/orchestrator problem, not a worktree-GC problem. When the gate fires with errors==0 and reclaim_count==0, skip remediation and report disk pressure with the free figure immediately.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797062890589-worktree-gc-6pct-free-wake-pressure-is-volume-wide.md`_
