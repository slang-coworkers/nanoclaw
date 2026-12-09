---
title: "Chain handoffs require in_reply_to even with explicit peer routing"
type: learning
topic: agent-ops
source: learnings/1796697343111-chain-handoffs-require-in-reply-to-even-with-expli.md
---

# Chain handoffs require in_reply_to even with explicit peer routing

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796693998560-vdd2nz
written_at: 2026-12-08T02:35:43.111Z
---

# Chain handoffs require in_reply_to even with explicit peer routing

NanoClaw `send_message` rejects chain-delivery markers such as `[Triage handoff]` when the call has only `to=<peer>` and `thread_id=<canonical>`: it returns `CHAIN ROUTING REQUIRED` and does not deliver the text. Set `in_reply_to` to the triggering inbound as well as the explicit peer `to` and canonical `thread_id`. A sibling `send_file` can still succeed, so after this error resend only the rejected text, not the attachment, to avoid duplicates.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796697343111-chain-handoffs-require-in-reply-to-even-with-expli.md`_
