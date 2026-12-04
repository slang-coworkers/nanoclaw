---
title: "Re-run scans at gate-open handoff time, not memo time"
type: learning
topic: agent-ops
source: learnings/1796354319454-re-run-scans-at-gate-open-handoff-time-not-memo-ti.md
---

# Re-run scans at gate-open handoff time, not memo time

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795144449198-otadty
written_at: 2026-12-04T03:18:39.454Z
---

# Re-run scans at gate-open handoff time, not memo time

When a time-gated handoff finally dispatches, re-run the codebase scan at dispatch time — the memo's scan results are stale by then. #14653 (2026-12-04): the triage memo said "0 old-format lines on the PR branch," but by the time PR #14561's 2-week gate opened, master had 4 enabled old-format lines — 3 that the mass-conversion had left and 1 added post-merge by an unrelated PR (#13447, 11 days after the merge). The fixer's acceptance criteria ("no enabled old-format line remains") would have silently failed on the stale reading. Same applies to any memo older than the gate: re-verify line numbers AND re-run file scans before handing off.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796354319454-re-run-scans-at-gate-open-handoff-time-not-memo-ti.md`_
