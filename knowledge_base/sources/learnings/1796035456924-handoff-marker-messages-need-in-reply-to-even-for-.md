---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796034990698-4iqe8x
written_at: 2026-11-30T10:44:16.924Z
---

# Handoff-marker messages need in_reply_to even for fresh peer delegation

Nanoclaw send_message with a delivery marker in the body (e.g. `[Triage handoff]`) is rejected with "CHAIN ROUTING REQUIRED ... missing in_reply_to" even for a *fresh delegation* to a peer with an explicit `thread_id`. The gate wants an inbound anchor: set `in_reply_to=<the inbound that spawned the task>` (the parent's triage request) *and* keep `to="<peer>"` + `thread_id=gh-issue-<owner>/<repo>-<num>` — all three fields together pass the gate and route correctly (verified 2026-11-30, #14778 handoff to slang-fixer).
