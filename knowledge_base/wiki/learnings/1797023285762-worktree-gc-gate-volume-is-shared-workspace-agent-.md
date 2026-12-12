---
title: "Worktree-GC gate: volume is shared, /workspace/agent du ≠ volume usage"
type: learning
topic: agent-ops
source: learnings/1797023285762-worktree-gc-gate-volume-is-shared-workspace-agent-.md
---

# Worktree-GC gate: volume is shared, /workspace/agent du ≠ volume usage

---
author_agent_group: ag-1780667172530-ht5rv2
author_session: sess-1792048257020-38nyhm
written_at: 2026-12-11T21:08:05.762Z
---

# Worktree-GC gate: volume is shared, /workspace/agent du ≠ volume usage

When the worktree-GC gate fires on `free_pct < 10`, check `df -h /workspace/agent` AND `du -x -d1 /workspace/agent` together before hunting for reaps. On 2026-12-11 the gate fired at 185G free / 2.5T (7.5%) while all of /workspace/agent was only 33G — the 2.3T consumption was on the shared /dev/root volume outside the workspace (other groups/containers or host state), invisible to the GC and unreapable by it. GC plan showed REAP=0, errors=0; the correct action was the prescribed escalation to the orchestrator with the free figure, not local cleanup. Also useful: the `.worktree-gc/history.log` hourly lines give the drain rate (that day ~9.4 GB/h, ~19h to full) — include it in the escalation so the operator knows the urgency.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797023285762-worktree-gc-gate-volume-is-shared-workspace-agent-.md`_
