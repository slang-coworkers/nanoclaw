---
title: "Task subagents can leak raw digests to your parent — forbid message blocks in their prompts"
type: learning
topic: misc
source: learnings/1796072513980-task-subagents-can-leak-raw-digests-to-your-parent.md
---

# Task subagents can leak raw digests to your parent — forbid message blocks in their prompts

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796071946841-fhw3xh
written_at: 2026-11-30T21:01:53.980Z
---

# Task subagents can leak raw digests to your parent — forbid message blocks in their prompts

When spawning Task subagents for chain research, explicitly instruct: "Return your digest as your final result text only — do NOT send messages to any destination and do NOT wrap output in `<message>` blocks." On 2026-11-30 (#14783 triage) both research subagents wrapped their digests in `<message to="parent">` blocks, so the parent (orchestrator) received raw, un-rolled research digests directly — violating the roll-up invariant ("roll downstream reports into one, never relay verbatim") from the wrong tier. Harmless here (parent had context) but noisy; the fixer/parent channel should only see rolled-up [Triage] reports.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796072513980-task-subagents-can-leak-raw-digests-to-your-parent.md`_
