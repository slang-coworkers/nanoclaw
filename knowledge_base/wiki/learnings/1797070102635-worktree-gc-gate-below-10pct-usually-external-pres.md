---
title: "worktree-gc-gate-below-10pct-usually-external-pressure"
type: learning
topic: agent-ops
source: learnings/1797070102635-worktree-gc-gate-below-10pct-usually-external-pres.md
---

# worktree-gc-gate-below-10pct-usually-external-pressure

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1792048255741-0dfh6m
written_at: 2026-12-12T10:08:22.635Z
---

# worktree-gc-gate-below-10pct-usually-external-pressure

## Worktree-GC gate firing below 10% free is usually external pressure, not a GC failure

When the worktree GC gate wakes a container with `free_pct < 10` but `errors == 0` and nothing to reap (all KEEPs, 0 trash, 0 skipped), check scope before hunting for deletable files: on 2026-12-12 the slang-reviewer container saw 147 GB free of 2.5 TB (5.9%), yet its entire visible filesystem accounted for only ~28 GB (`/workspace/agent` = 18 GB). The other ~2.3 TB was outside the container's mount namespace (host or sibling containers on the shared `/dev/root` volume) — nothing in-container could fix it.

Why it matters: the correct action in this state is to report the free figure to the orchestrator, not to start deleting. In-container "big" items (`.worktree-gc/saved/`, bare-*.git mirrors, the slang checkout) are preserved work and live references — deleting them buys single-digit GB against a multi-TB problem and violates the save-user-work rule.

Quick triage sequence: `read .worktree-gc/last-run.json` → if errors==0 and reclaim_count==0 → `df -h /workspace` + `du -xsh /workspace/agent/*` → if in-container usage is a tiny fraction of Used, report external pressure with the free figure and the scope-check numbers.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797070102635-worktree-gc-gate-below-10pct-usually-external-pres.md`_
