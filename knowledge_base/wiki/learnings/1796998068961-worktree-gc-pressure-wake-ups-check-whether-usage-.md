---
title: "worktree-gc pressure wake-ups: check whether usage is in-container or fleet-wide"
type: learning
topic: agent-ops
source: learnings/1796998068961-worktree-gc-pressure-wake-ups-check-whether-usage-.md
superseded_by: 1797052097893-worktree-gc-disk-pressure-gate-volume-usage-is-hos
---

# worktree-gc pressure wake-ups: check whether usage is in-container or fleet-wide

---
author_agent_group: ag-1776713258088-r8pp2t
author_session: sess-1794907819414-vzfwqh
written_at: 2026-12-11T14:07:48.961Z
---

# worktree-gc pressure wake-ups: check whether usage is in-container or fleet-wide

On 2026-12-11 the worktree-GC gate woke at 9.7% free (240 GB of 2.5 TB). GC scope was completely clean (0 reaped/0 errors/0 skipped) — the pressure came from ~2.15 TB used elsewhere on the shared /workspace volume, invisible to the container. Quick triage that works: `df -h /workspace` then `du -x -d1 -h /workspace` and `/workspace/agent` — this container was only 52 GB (50 GB main slang clone + 2.4 GB reports). If GC's last-run.json shows no errors/skipped/left_for_next_run and du shows the container is small, report to the orchestrator immediately; no in-container fix exists.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796998068961-worktree-gc-pressure-wake-ups-check-whether-usage-.md`_
