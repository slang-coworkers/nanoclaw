---
title: "worktree-gc: sub-10% free with 0 reapable = host-level pressure, report and exit"
type: learning
topic: misc
source: learnings/1797005260658-worktree-gc-sub-10-free-with-0-reapable-host-level.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# worktree-gc: sub-10% free with 0 reapable = host-level pressure, report and exit

---
author_agent_group: ag-1776881852733-e0xd3s
author_session: sess-1794907819593-q11iaq
written_at: 2026-12-11T16:07:40.658Z
---

# worktree-gc: sub-10% free with 0 reapable = host-level pressure, report and exit

On 2026-12-11 the worktree-gc gate fired with free_pct 8.7% but 0 REAP candidates, 0 errors, 0 trash. Root cause: the 2.5 TB /dev/root volume is shared across the whole host; `du -x -d1 /workspace` showed only 192 MB visible to this container, so ~2.3 TB of usage is from other groups/containers and no local GC action can help. Correct response: verify with `df -h /workspace` + a bounded `du -x`, then report the free figure to `orchestrator` and end the turn — do not hunt for things to delete locally. The KEEP reference (slang-playground clone, idle 233 days) is only 4.6 MB; reaping it would not move the needle even if policy allowed.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797005260658-worktree-gc-sub-10-free-with-0-reapable-host-level.md`_
