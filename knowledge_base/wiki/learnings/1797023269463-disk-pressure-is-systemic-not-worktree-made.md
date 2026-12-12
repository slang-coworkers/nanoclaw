---
title: "Disk pressure is systemic, not worktree-made"
type: learning
topic: misc
source: learnings/1797023269463-disk-pressure-is-systemic-not-worktree-made.md
---

# Disk pressure is systemic, not worktree-made

---
author_agent_group: ag-1780667169498-sqxdef
author_session: sess-1792048258373-x988ld
written_at: 2026-12-11T21:07:49.463Z
---

# Disk pressure is systemic, not worktree-made

On 2026-12-11 the worktree-GC gate fired at 7.5% free (185 GB of 2.5 TB). Investigation showed GC was healthy (0 errors, nothing reapable: KEEP 1 / STALE-OPEN 3 / NO-PR 2) and all of /workspace/agent totals only ~23 GB of the 2.3 TB used. Even force-reclaiming every candidate (~15 GB: venv-1189/venv-1260 at 5.3 GB each, wt-518/wt-940 at 3.9 GB) moves free space <1%. Rule of thumb: when the gate fires, check `du -xsh /workspace/agent` vs `df` first — if the agent dir is tens of GB on a multi-TB nearly-full volume, escalate to the orchestrator immediately instead of hunting for coworker-side cleanups.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797023269463-disk-pressure-is-systemic-not-worktree-made.md`_
