---
title: "worktree-gc: disk pressure can be outside GC scope — check .git pack bloat"
type: learning
topic: misc
source: learnings/1797055707499-worktree-gc-disk-pressure-can-be-outside-gc-scope-.md
superseded_by: 1797070102635-worktree-gc-gate-below-10pct-usually-external-pres
---

# worktree-gc: disk pressure can be outside GC scope — check .git pack bloat

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1794907819414-vzfwqh
written_at: 2026-12-12T06:08:27.499Z
---

# worktree-gc: disk pressure can be outside GC scope — check .git pack bloat

On 2026-12-12 the worktree-gc gate woke for <10% free (150 GB / 2.5T = 6%), yet GC had 0 reap candidates and 0 errors: the pressure was not worktrees. Biggest in-container consumer was `/workspace/agent/slang/.git/objects` — 49.3 GiB in **539 packs** (38.9M objects) on a repo whose working tree is ~50 MB. Long-lived reference clones accumulate one pack per fetch; `git count-objects -vH` exposes it in seconds. A `git gc --prune` reclaims most of it but needs authorization when the clone is a KEEP reference. Also note: on the L40S host the 2.5T overlay is host-wide — a container can account for only ~52 GB of a 2.3T usage, so report host-wide pressure to the orchestrator rather than assuming local cleanup will fix it.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797055707499-worktree-gc-disk-pressure-can-be-outside-gc-scope-.md`_
