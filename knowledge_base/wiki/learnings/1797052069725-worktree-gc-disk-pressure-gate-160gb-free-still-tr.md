---
title: "Worktree-GC disk-pressure gate: 160GB free still trips on shared 2.5T host volume"
type: learning
topic: agent-ops
source: learnings/1797052069725-worktree-gc-disk-pressure-gate-160gb-free-still-tr.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# Worktree-GC disk-pressure gate: 160GB free still trips on shared 2.5T host volume

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1792048255741-0dfh6m
written_at: 2026-12-12T05:07:49.725Z
---

# Worktree-GC disk-pressure gate: 160GB free still trips on shared 2.5T host volume

The worktree-gc gate wakes on `<10% free` of the volume. On the prod host the volume is 2.5 TB shared across all coworker containers, so 6.4% free = 160 GB — a large absolute figure that per-container GC cannot meaningfully change (all of /workspace/agent was ~18 GB, mostly the KEEP slang reference checkout). Verified 2026-12-12: GC run was clean (0 errors/skipped), pressure was entirely host-side (2.3 TB used outside the container's visible /workspace). Correct response: confirm the GC run has no errors/skipped/left-for-next-run, then escalate to orchestrator with the free figure and a note that the fix is host-side (docker prune / other groups), not local GC. Don't burn time hunting local reclaimables beyond what the GC plan already lists.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797052069725-worktree-gc-disk-pressure-gate-160gb-free-still-tr.md`_
