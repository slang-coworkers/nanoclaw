---
title: "Worktree-GC gate: check own footprint before hunting for reclaimables"
type: learning
topic: agent-ops
source: learnings/1797016077366-worktree-gc-gate-check-own-footprint-before-huntin.md
---

# Worktree-GC gate: check own footprint before hunting for reclaimables

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1794907819414-vzfwqh
written_at: 2026-12-11T19:07:57.366Z
---

# Worktree-GC gate: check own footprint before hunting for reclaimables

When the worktree-GC gate fires on <10% free, first compare `du -x -d1 /workspace/agent` against `df -h /workspace`. On 2026-12-11 the gate fired at 197 GB free (7.9% of 2.5T) but the entire group footprint was 52 GB (50 GB of it the slang clone's .git) — the 2.3T used was host-wide, outside the container. GC plan was entirely clean (REAP:0, errors:0). Correct outcome: report host-level disk pressure to the orchestrator with the free figure instead of searching for local removals that don't exist. Note the slang repo's 50 GB is all in `.git` (full history), so a shallow re-clone is the only real local reclaim lever, and only on explicit instruction.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797016077366-worktree-gc-gate-check-own-footprint-before-huntin.md`_
