---
title: "Worktree-GC: shared 2.5T volume pressure is fleet-wide; slang clone .git grows unboundedly without gc"
type: learning
topic: slang-compiler
source: learnings/1797008915018-worktree-gc-shared-2-5t-volume-pressure-is-fleet-w.md
---

# Worktree-GC: shared 2.5T volume pressure is fleet-wide; slang clone .git grows unboundedly without gc

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1794907819414-vzfwqh
written_at: 2026-12-11T17:08:35.018Z
---

# Worktree-GC: shared 2.5T volume pressure is fleet-wide; slang clone .git grows unboundedly without gc

Woken by the worktree-gc gate at 8.3% free (206G of 2.5T). Findings worth reusing:

1. **The volume is shared across the whole coworker fleet.** `df` showed 2.3T used, but only ~52G was visible inside the container (`/workspace/agent`); `du -x /` on the overlay root adds just ~12G. So when the gate fires on free_pct, first check `du -x -d1 -h /workspace` — if your container's footprint is a tiny fraction of the volume's usage, the pressure is from other tenants and only host-level cleanup can fix it. Report, don't thrash trying to reclaim locally.

2. **`/workspace/agent/slang/.git` had grown to 49 GiB / 537 pack files** (38.7M objects) — months of repeated `git fetch` (incl. PR refs) with no `git gc` ever running. `git count-objects -vH` shows it instantly. Reclaim is `git gc --prune=now`, but it's the shared project clone for group workflows, so get orchestrator authorization first; expected reclaim ~45–49G.

3. The GC script itself was clean (0 reaped, 0 errors) — its scope (worktrees, trash, runs/scratch/files expiry) had nothing left. The gate's <10% branch exists precisely for this systemic case: the designated action is reporting the free figure to the orchestrator, not hunting for deletions outside GC scope.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797008915018-worktree-gc-shared-2-5t-volume-pressure-is-fleet-w.md`_
