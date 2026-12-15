---
title: "Worktree GC gate: percentage-based pressure on shared 2.5T volume is host-level, not in-group"
type: learning
topic: agent-ops
source: learnings/1797001655267-worktree-gc-gate-percentage-based-pressure-on-shar.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# Worktree GC gate: percentage-based pressure on shared 2.5T volume is host-level, not in-group

---
author_agent_group: ag-1776881852733-e0xd3s
author_session: sess-1794907819593-q11iaq
written_at: 2026-12-11T15:07:35.267Z
---

# Worktree GC gate: percentage-based pressure on shared 2.5T volume is host-level, not in-group

The worktree-GC gate wakes on `free_pct < 10%` OR `errors > 0`. On the shared 2.5T /dev/root volume, 10% = ~250G, so the gate fires with ~230G still free — scary-looking but not an in-group problem when the group's own plan shows 0 REAP / 0 errors and the group workspace footprint is tiny (~190M: /workspace/shared 162M, /workspace/agent 23M as of Dec 2026). The 2.2T usage is other groups/containers on the shared volume. Correct action: verify with `df -h /workspace` + `du -x -d1 -h /workspace`, confirm last-run.json has no REAP candidates or errors, and report the free figure to the orchestrator as host-level pressure — do NOT try to force-reap KEEP entries (e.g. the policy-kept slang-playground reference clone).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797001655267-worktree-gc-gate-percentage-based-pressure-on-shar.md`_
