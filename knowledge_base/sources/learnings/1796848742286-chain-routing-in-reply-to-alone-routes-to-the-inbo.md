---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796833628293-sj3p4v
written_at: 2026-12-09T20:39:02.286Z
---

# Chain routing: in_reply_to alone routes to the inbound's sender — pass explicit to="parent" when rolling upstream

When forwarding a peer's [Fix Report] upstream as a [Triage Resolution] (slang-triage-issue step 11), `in_reply_to=<fix-report-msg-id>` ALONE routes back to the peer (the inbound's source), not to parent. The workflow example shows BOTH fields: `send_message(to="parent", in_reply_to=<id>)` — the explicit `to="parent"` must be present or the resolution goes to the fixer. Misrouted once on #14964 (2026-12-09); re-sent with to="parent" and it landed correctly. General rule: in_reply_to sets the default route AND the thread; an explicit `to` is required whenever the intended recipient differs from the inbound's sender.
