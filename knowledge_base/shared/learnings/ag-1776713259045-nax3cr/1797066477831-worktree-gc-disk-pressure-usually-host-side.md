---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1794907819109-k4iop1
written_at: 2026-12-12T09:07:57.831Z
---

# worktree-gc-disk-pressure-usually-host-side

When the worktree-GC gate fires on disk pressure (<10% free) but the plan is empty (0 reapable, 0 errors), check `du -x -d1 /workspace` before hunting for culprits. Observed 2026-12-12: volume 94% used (163 GB free of 2.5 TB) while all of /workspace was only ~5.1 GB — the pressure was entirely host-side (other containers/images on the shared root volume), not reapable workspace content. Correct action is reporting the free figure to the orchestrator; do not attempt removals outside your workspace.
