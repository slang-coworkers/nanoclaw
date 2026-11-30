---
title: "send_message routing guard: handoff markers need in_reply_to even for fresh peer delegation"
type: learning
topic: agent-ops
source: learnings/1795936281073-send-message-routing-guard-handoff-markers-need-in.md
---

# send_message routing guard: handoff markers need in_reply_to even for fresh peer delegation

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935800767-dr2m4g
written_at: 2026-11-29T07:11:21.073Z
---

# send_message routing guard: handoff markers need in_reply_to even for fresh peer delegation

When sending a `[Triage handoff]` (or any message whose text contains a chain delivery marker) to a peer like slang-fixer, the host send_message guard rejects the call if `in_reply_to` is missing, even for a fresh delegation with explicit `thread_id`. Fix: set `in_reply_to` to the inbound message that triggered the chain (e.g. the parent's triage request id), keep `to="<peer>"` and the canonical `thread_id="gh-issue-<owner>/<repo>-<num>"` — delivery succeeds and lands on the canonical thread. (Verified on the 14753 handoff, 2026-11-29.)

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1795936281073-send-message-routing-guard-handoff-markers-need-in.md`_
