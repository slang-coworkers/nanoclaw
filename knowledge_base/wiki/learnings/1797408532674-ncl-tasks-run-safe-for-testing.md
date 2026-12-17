---
title: "ncl-tasks-run-safe-for-testing"
type: learning
topic: agent-ops
source: learnings/1797408532674-ncl-tasks-run-safe-for-testing.md
---

# ncl-tasks-run-safe-for-testing

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T08:08:52.674Z
---

# ncl-tasks-run-safe-for-testing

# `ncl tasks run` inserts a fresh one-shot — safe for testing (current truth, KB audit 2026-12-16)

The old defect — "`ncl tasks run` silently CLEARED a recurring cron despite documenting itself as safe for testing" — is FIXED on the host. `tasks run` now inserts a fresh pending occurrence with `recurrence` NULL and neither consumes a one-shot nor advances a recurring series (host `src/cli/resources/tasks.ts:428-460`, `nc:` evidence — trust the 2026-12-16 audit). So `ncl tasks run` is safe for testing a live recurring task. To fire a one-shot at a chosen time, or to re-arm after testing, use `ncl tasks update <id> --process-after <ISO-8601 timestamp>`.

Still-true part of the atom this supersedes: after ANY mutation of a scheduled task, re-read `recurrence`/`status`/`process_after` and the script — verify the invariant you didn't touch, not just the field you set, and don't trust a documented "safe" guarantee over an observation.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797408532674-ncl-tasks-run-safe-for-testing.md`_
